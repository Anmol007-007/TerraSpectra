"""Hybrid 3D-CNN + Vision Transformer (HybridCNNViT) for hyperspectral crop disease forecasting.

Combines 3D convolutional representations targeting local spatial-spectral correlations with
global self-attention tokens for multi-task state classification, severity regression,
and 21-day blight lead-time forecasting.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Sequence

import torch
import torch.nn as nn
from torch import Tensor

from terraspectra.models.attention import TransformerEncoder
from terraspectra.models.blocks3d import ResidualBlock3D, StemBlock3D
from terraspectra.models.heads import MultiTaskHeads
from terraspectra.models.registry import model_registry
from terraspectra.models.tokens import CNNToTokenAdapter, LearnedPositionalEmbedding

logger = logging.getLogger(__name__)


@dataclass
class HybridConfig:
    """Hyperparameter configuration for HybridCNNViT architecture.

    Attributes:
        in_channels: Number of input channels (1 for PCA/hyperspectral volumetric patch).
        depth: Number of spectral bands or PCA components (D=32).
        patch_size: Spatial patch size (H=W=11).
        cnn_base_channels: Base channels for 3D-CNN stem (c1=16).
        cnn_stem_kernel: Kernel size for 3D stem convolution.
        use_se: Whether to apply SE spectral attention in residual blocks.
        cnn_dropout: Dropout probability in 3D-CNN stages.
        adapter_group_size: Spectral grouping size for token adapter (g=4).
        adapter_spatial_pooling: Spatial pooling mode for adapter ('avg' or 'center').
        d_model: Transformer token dimension (128).
        n_layers: Number of Transformer encoder blocks (4).
        n_heads: Number of attention heads (4).
        mlp_ratio: Ratio of hidden dimension in MLP to d_model (4.0).
        vit_dropout: Dropout probability in Transformer layers.
        attention_dropout: Dropout on attention weights.
        stochastic_depth: Maximum drop-path rate.
        num_classes: Number of disease state classes (3: healthy, pre-symptomatic, diseased).
        forecast_horizons: Lead-time horizons in days (7, 14, 21).
        fuse_cnn_features: Whether to fuse CNN pooled features with ViT CLS token.
        fusion_type: Fusion mechanism ('concat' or 'add').
        freeze_cnn: Whether to freeze the 3D-CNN backbone during training.
        use_compile: Whether to wrap forward pass with torch.compile.
    """

    in_channels: int = 1
    depth: int = 32
    patch_size: int = 11
    cnn_base_channels: int = 16
    cnn_stem_kernel: tuple[int, int, int] = (3, 3, 3)
    use_se: bool = True
    cnn_dropout: float = 0.1
    adapter_group_size: int = 4
    adapter_spatial_pooling: Literal["avg", "center"] = "avg"
    d_model: int = 128
    n_layers: int = 4
    n_heads: int = 4
    mlp_ratio: float = 4.0
    vit_dropout: float = 0.1
    attention_dropout: float = 0.1
    stochastic_depth: float = 0.1
    num_classes: int = 3
    forecast_horizons: list[int] = field(default_factory=lambda: [7, 14, 21])
    fuse_cnn_features: bool = True
    fusion_type: Literal["concat", "add"] = "concat"
    freeze_cnn: bool = False
    use_compile: bool = False
    extra: dict[str, Any] = field(default_factory=dict)


class HybridCNNViT(nn.Module):
    """Hybrid 3D-CNN and Vision Transformer Model.

    Pipeline:
    1. Input volume: [B, 1, D=32, H=11, W=11]
    2. 3D-CNN Stem & Residual stages -> [B, 64, D'=16, H'=11, W'=11]
    3. Spatial pooling & Spectral Grouping Adapter -> [B, T=4, d_model=128]
    4. Learnable CLS token & Positional Embedding -> [B, 1+T=5, 128]
    5. Transformer Encoder Stack -> [B, 5, 128]
    6. Feature Fusion (CNN pooled + CLS token) -> [B, d_fused]
    7. Multi-Task Heads: logits [B, 3], severity [B, 1], forecast [B, 1], horizon_logits [B, 3].
    """

    def __init__(self, config: HybridConfig | None = None, **kwargs: Any) -> None:
        super().__init__()
        if config is None:
            config = HybridConfig(**kwargs)
        self.config = config

        c1 = config.cnn_base_channels  # 16
        c2 = c1 * 2  # 32
        c3 = c1 * 4  # 64
        self.c_cnn_out = c3
        self.d_cnn_out = config.depth // 2  # 32 // 2 = 16

        # 1. 3D Convolutional Stem
        self.stem = StemBlock3D(
            in_channels=config.in_channels,
            out_channels=c1,
            kernel_size=config.cnn_stem_kernel,
        )

        # 2. 3D Residual Stages (Stage 2 halves depth with stride (2,1,1))
        self.layer1 = ResidualBlock3D(
            in_channels=c1,
            out_channels=c2,
            stride=(1, 1, 1),
            use_se=config.use_se,
            dropout=config.cnn_dropout,
        )
        self.layer2 = ResidualBlock3D(
            in_channels=c2,
            out_channels=c3,
            stride=(2, 1, 1),
            use_se=config.use_se,
            dropout=config.cnn_dropout,
        )

        # Global CNN pooling representation
        self.cnn_pool = nn.AdaptiveAvgPool3d((1, 1, 1))
        self.cnn_proj = nn.Linear(c3, config.d_model)

        # 3. CNN-to-Token Feature Adapter
        self.adapter = CNNToTokenAdapter(
            in_channels=c3,
            spectral_dim=self.d_cnn_out,
            group_size=config.adapter_group_size,
            d_model=config.d_model,
            spatial_pooling=config.adapter_spatial_pooling,
        )
        num_tokens = self.adapter.num_tokens  # 16 // 4 = 4

        # 4. ViT CLS token and Positional Embedding
        self.cls_token = nn.Parameter(torch.zeros(1, 1, config.d_model))
        nn.init.trunc_normal_(self.cls_token, std=0.02)

        self.pos_embed = LearnedPositionalEmbedding(
            seq_len=1 + num_tokens, d_model=config.d_model
        )
        self.token_dropout = nn.Dropout(config.vit_dropout)

        # 5. Transformer Encoder Stack
        self.encoder = TransformerEncoder(
            d_model=config.d_model,
            n_layers=config.n_layers,
            n_heads=config.n_heads,
            mlp_ratio=config.mlp_ratio,
            dropout=config.vit_dropout,
            attn_dropout=config.attention_dropout,
            stochastic_depth=config.stochastic_depth,
        )

        # 6. Feature Fusion Dimension
        if config.fuse_cnn_features:
            if config.fusion_type == "concat":
                d_fused = config.d_model * 2
            elif config.fusion_type == "add":
                d_fused = config.d_model
            else:
                raise ValueError(f"Unknown fusion_type: {config.fusion_type}")
        else:
            d_fused = config.d_model

        self.d_fused = d_fused
        self.fusion_norm = nn.LayerNorm(d_fused)

        # 7. Multi-Task Heads
        self.heads = MultiTaskHeads(
            in_features=d_fused,
            num_classes=config.num_classes,
            horizons=config.forecast_horizons,
            dropout=config.vit_dropout,
        )

        # Freeze CNN if configured
        if config.freeze_cnn:
            self.freeze_cnn_backbone(True)

        # Optional compilation
        if config.use_compile:
            self.compile_model()

    def freeze_cnn_backbone(self, freeze: bool = True) -> None:
        """Freeze or unfreeze the 3D-CNN stem and residual stages."""
        for module in [self.stem, self.layer1, self.layer2, self.cnn_pool, self.cnn_proj]:
            for param in module.parameters():
                param.requires_grad = not freeze
        logger.info("3D-CNN backbone freeze state set to %s", freeze)

    def load_cnn_pretrained(
        self,
        weights_or_path: str | Path | dict[str, Tensor],
        strict: bool = False,
    ) -> None:
        """Load pretrained CNN3DClassifier backbone weights into the hybrid model stem/layers."""
        if isinstance(weights_or_path, (str, Path)):
            state = torch.load(weights_or_path, map_location="cpu", weights_only=True)
            if "model_state_dict" in state:
                state = state["model_state_dict"]
            elif "state_dict" in state:
                state = state["state_dict"]
        else:
            state = weights_or_path

        # Match stem and layer prefix
        stem_state: dict[str, Tensor] = {}
        for k, v in state.items():
            if k.startswith(("stem.", "layer1.", "layer2.")):
                stem_state[k] = v

        missing, unexpected = self.load_state_dict(stem_state, strict=strict)
        logger.info(
            "Loaded pretrained CNN backbone: %d weights loaded (missing=%d, unexpected=%d)",
            len(stem_state),
            len(missing),
            len(unexpected),
        )

    def parameter_count_report(self) -> dict[str, int]:
        """Return breakdown of parameter counts by component."""
        cnn_params = sum(
            p.numel() for m in [self.stem, self.layer1, self.layer2, self.cnn_proj] for p in m.parameters()
        )
        adapter_params = sum(p.numel() for p in self.adapter.parameters())
        vit_params = (
            sum(p.numel() for p in self.encoder.parameters())
            + self.cls_token.numel()
            + sum(p.numel() for p in self.pos_embed.parameters())
        )
        head_params = sum(p.numel() for p in self.heads.parameters())
        total_params = sum(p.numel() for p in self.parameters())
        trainable_params = sum(p.numel() for p in self.parameters() if p.requires_grad)

        return {
            "cnn_backbone": cnn_params,
            "adapter": adapter_params,
            "vit_backbone": vit_params,
            "heads": head_params,
            "total": total_params,
            "trainable": trainable_params,
        }

    def compile_model(self) -> None:
        """Apply torch.compile to the model if supported in the environment."""
        try:
            # torch.compile requires PyTorch >= 2.0
            if hasattr(torch, "compile"):
                self.forward = torch.compile(self.forward)  # type: ignore[assignment]
                logger.info("HybridCNNViT compiled with torch.compile")
        except Exception as exc:
            logger.warning("torch.compile failed or is unsupported on this platform: %s", exc)

    def extract_features(
        self,
        x: Tensor,
        return_attention_weights: bool = False,
    ) -> tuple[Tensor, list[Tensor] | None, Tensor]:
        """Extract fused CNN and ViT latent features.

        Args:
            x: Input volume [B, C, D, H, W].
            return_attention_weights: Whether to extract attention weight tensors.

        Returns:
            Tuple of (fused_features [B, d_fused], attn_weights, cnn_feature_map).
        """
        # 1. 3D-CNN stem & stages
        x_stem = self.stem(x)
        x_l1 = self.layer1(x_stem)
        cnn_feat = self.layer2(x_l1)  # [B, 64, 16, H, W]

        # 2. Token Adapter
        tokens = self.adapter(cnn_feat)  # [B, T=4, d_model=128]

        # 3. Prepend CLS token and add Positional Embedding
        b = tokens.size(0)
        cls_tokens = self.cls_token.expand(b, -1, -1)
        x_seq = torch.cat((cls_tokens, tokens), dim=1)  # [B, 1+T, d_model]
        x_seq = self.token_dropout(self.pos_embed(x_seq))

        # 4. ViT Encoder
        attn_weights = None
        if return_attention_weights:
            enc_res = self.encoder(x_seq, return_attention_weights=True)
            encoded_tokens, attn_weights = enc_res  # type: ignore[misc]
        else:
            encoded_tokens = self.encoder(x_seq, return_attention_weights=False)
            assert isinstance(encoded_tokens, Tensor)

        cls_features = encoded_tokens[:, 0]  # [B, d_model]

        # 5. Fusion with pooled CNN features
        if self.config.fuse_cnn_features:
            cnn_pooled = self.cnn_pool(cnn_feat).squeeze(-1).squeeze(-1).squeeze(-1)  # [B, 64]
            cnn_proj_feat = self.cnn_proj(cnn_pooled)  # [B, d_model]

            if self.config.fusion_type == "concat":
                fused = torch.cat([cls_features, cnn_proj_feat], dim=-1)  # [B, 2*d_model]
            else:
                fused = cls_features + cnn_proj_feat  # [B, d_model]
        else:
            fused = cls_features

        fused = self.fusion_norm(fused)
        return fused, attn_weights, cnn_feat

    def forward(
        self,
        x: Tensor,
        return_attention_weights: bool = False,
        return_auxiliary: bool = False,
    ) -> dict[str, Tensor]:
        """Forward pass predicting multi-task outputs.

        Args:
            x: Input volume [B, C, D, H, W].
            return_attention_weights: If True, includes attention matrices in output.
            return_auxiliary: If True, includes intermediate features in output dict.

        Returns:
            Dictionary with 'logits', 'severity', 'days_to_symptoms', 'horizon_logits', 'features'.
        """
        fused_features, attn_weights, cnn_feat = self.extract_features(
            x, return_attention_weights=return_attention_weights
        )

        outputs = self.heads(fused_features)
        outputs["features"] = fused_features

        if return_auxiliary:
            outputs["cnn_features"] = cnn_feat

        if return_attention_weights and attn_weights is not None:
            # Stack attention matrices across layers: [n_layers, B, n_heads, S, S]
            outputs["attention_weights"] = torch.stack(attn_weights, dim=0)

        return outputs


# Register in global model registry
model_registry.register("hybrid_cnn_vit_v1", HybridCNNViT)
model_registry.register("hybrid_cnn_vit", HybridCNNViT)
model_registry.register("HybridCNNViT", HybridCNNViT)
