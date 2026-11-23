"""Temporal encoder modules and spatial-spectral-temporal hybrid architecture.

Supports:
- TemporalGRU: Recurrent temporal sequence encoder with hidden state pooling.
- TemporalTransformer: Multi-head self-attention sequence encoder with temporal position encodings.
- SpatialSpectralTemporalHybrid: End-to-end model fusing 3D-CNN + ViT spatial-spectral
  features across K acquisitions with temporal sequence encodings, producing 21-day lead time
  and multi-horizon (7, 14, 21 day) risk predictions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import torch
import torch.nn as nn
from torch import Tensor

from terraspectra.models.hybrid import HybridCNNViT, HybridConfig


@dataclass
class TemporalConfig:
    """Configuration for temporal encoder and spatial-spectral-temporal hybrid.

    Attributes:
        temporal_mode: Temporal sequence encoder architecture ('gru' or 'transformer').
        d_model: Feature dimension of spatial-spectral embeddings (128).
        d_temporal: Hidden dimension of temporal encoder (128).
        n_temporal_layers: Number of GRU or Transformer layers (2).
        n_temporal_heads: Number of attention heads for temporal Transformer (4).
        time_dim: Dimension of raw input time/DOY encodings (4).
        temporal_dropout: Dropout probability in temporal encoder (0.1).
        bidirectional: Whether GRU is bidirectional (default True).
        fusion_mode: Feature fusion ('concat', 'add', 'gate').
        num_classes: Number of disease state classes (3).
        forecast_horizons: Lead-time horizons in days ([7, 14, 21]).
        hybrid_config: Base HybridConfig for spatial-spectral feature extraction.
    """

    temporal_mode: Literal["gru", "transformer"] = "transformer"
    d_model: int = 128
    d_temporal: int = 128
    n_temporal_layers: int = 2
    n_temporal_heads: int = 4
    time_dim: int = 4
    temporal_dropout: float = 0.1
    bidirectional: bool = True
    fusion_mode: Literal["concat", "add", "gate"] = "concat"
    num_classes: int = 3
    forecast_horizons: list[int] = field(default_factory=lambda: [7, 14, 21])
    hybrid_config: HybridConfig | None = None


class TemporalGRU(nn.Module):
    """Gated Recurrent Unit (GRU) encoder for multitemporal satellite sequences."""

    def __init__(
        self,
        in_features: int,
        hidden_dim: int = 128,
        num_layers: int = 2,
        dropout: float = 0.1,
        bidirectional: bool = True,
    ) -> None:
        super().__init__()
        self.hidden_dim = hidden_dim
        self.bidirectional = bidirectional
        self.num_directions = 2 if bidirectional else 1

        self.gru = nn.GRU(
            input_size=in_features,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
            bidirectional=bidirectional,
        )

        out_features = hidden_dim * self.num_directions
        self.proj = (
            nn.Linear(out_features, hidden_dim)
            if out_features != hidden_dim
            else nn.Identity()
        )
        self.norm = nn.LayerNorm(hidden_dim)

    def forward(self, x: Tensor) -> tuple[Tensor, Tensor]:
        """Forward pass.

        Args:
            x: Input sequence tensor [B, K, in_features].

        Returns:
            Tuple of:
            - sequence_out: [B, K, hidden_dim]
            - pooled_out: Last step pooled representation [B, hidden_dim]
        """
        out, _ = self.gru(x)  # out: [B, K, hidden_dim * num_directions]
        out_proj = self.norm(self.proj(out))  # [B, K, hidden_dim]
        pooled = out_proj[:, -1, :]  # [B, hidden_dim]
        return out_proj, pooled


class TemporalTransformer(nn.Module):
    """Transformer self-attention encoder for multitemporal satellite sequences."""

    def __init__(
        self,
        in_features: int,
        d_model: int = 128,
        n_heads: int = 4,
        num_layers: int = 2,
        dropout: float = 0.1,
        max_len: int = 32,
    ) -> None:
        super().__init__()
        self.d_model = d_model
        self.input_proj = (
            nn.Linear(in_features, d_model)
            if in_features != d_model
            else nn.Identity()
        )

        # Learnable positional embeddings for sequence timesteps
        self.pos_embed = nn.Parameter(torch.randn(1, max_len, d_model) * 0.02)
        # Learnable sequence aggregation token (CLS-like)
        self.seq_token = nn.Parameter(torch.randn(1, 1, d_model) * 0.02)

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=n_heads,
            dim_feedforward=d_model * 4,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )
        self.encoder = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)
        self.norm = nn.LayerNorm(d_model)

    def forward(self, x: Tensor) -> tuple[Tensor, Tensor]:
        """Forward pass.

        Args:
            x: Input sequence tensor [B, K, in_features].

        Returns:
            Tuple of:
            - sequence_out: [B, K, d_model]
            - pooled_out: CLS-token pooled representation [B, d_model]
        """
        b, k, _ = x.shape
        h = self.input_proj(x)  # [B, K, d_model]

        # Add positional embedding for the first K steps
        h = h + self.pos_embed[:, :k, :]

        # Prepend sequence aggregation token: [B, 1 + K, d_model]
        seq_tokens = self.seq_token.expand(b, -1, -1)
        h_with_seq = torch.cat([seq_tokens, h], dim=1)

        out = self.encoder(h_with_seq)  # [B, 1 + K, d_model]
        out = self.norm(out)

        pooled = out[:, 0, :]  # [B, d_model]
        seq_out = out[:, 1:, :]  # [B, K, d_model]
        return seq_out, pooled


class SpatialSpectralTemporalHybrid(nn.Module):
    """End-to-end Spatial-Spectral-Temporal Hybrid for 21-day blight forecasting.

    Processes sequences of K hyperspectral cube patches:
    1. Spatial-spectral backbone extracts features z_t for each acquisition t in 1..K.
    2. Time encodings (DOY sin/cos + delta days) are projected and concatenated with z_t.
    3. Temporal encoder (GRU or Transformer) models disease progression over time.
    4. Multi-modal fusion combines spatial-spectral latest state with temporal trajectory.
    5. Multi-task prediction heads output:
       - Disease state classification (healthy, pre-symptomatic, diseased)
       - Severity score in [0, 1]
       - Continuous days to symptoms
       - Per-horizon blight probabilities for 7, 14, 21 days.
    """

    def __init__(
        self,
        config: TemporalConfig | None = None,
        **kwargs: Any,  # noqa: ANN401
    ) -> None:
        super().__init__()
        if config is None:
            config = TemporalConfig(**kwargs)
        self.config = config

        # Base spatial-spectral hybrid backbone
        hybrid_cfg = config.hybrid_config or HybridConfig()
        self.backbone = HybridCNNViT(hybrid_cfg)

        d_backbone = self.backbone.d_fused
        in_temporal = d_backbone + config.time_dim

        # Temporal sequence encoder
        if config.temporal_mode == "gru":
            self.temporal_encoder: nn.Module = TemporalGRU(
                in_features=in_temporal,
                hidden_dim=config.d_temporal,
                num_layers=config.n_temporal_layers,
                dropout=config.temporal_dropout,
                bidirectional=config.bidirectional,
            )
        else:
            self.temporal_encoder = TemporalTransformer(
                in_features=in_temporal,
                d_model=config.d_temporal,
                n_heads=config.n_temporal_heads,
                num_layers=config.n_temporal_layers,
                dropout=config.temporal_dropout,
            )

        # Feature fusion
        if config.fusion_mode == "concat":
            fused_dim = d_backbone + config.d_temporal
        elif config.fusion_mode in ("add", "gate"):
            fused_dim = config.d_temporal
            self.proj_backbone = (
                nn.Linear(d_backbone, config.d_temporal)
                if d_backbone != config.d_temporal
                else nn.Identity()
            )
            if config.fusion_mode == "gate":
                self.gate = nn.Sequential(
                    nn.Linear(d_backbone + config.d_temporal, config.d_temporal),
                    nn.Sigmoid(),
                )
        else:
            fused_dim = d_backbone + config.d_temporal

        self.fused_dim = fused_dim
        self.fusion_norm = nn.LayerNorm(fused_dim)

        # Prediction Heads
        # 1. State classification
        self.state_head = nn.Sequential(
            nn.Dropout(config.temporal_dropout),
            nn.Linear(fused_dim, config.num_classes),
        )

        # 2. Continuous severity
        self.severity_head = nn.Sequential(
            nn.Dropout(config.temporal_dropout),
            nn.Linear(fused_dim, 1),
            nn.Sigmoid(),
        )

        # 3. Continuous days to symptoms (Softplus ensures positive forecast days)
        self.forecast_head = nn.Sequential(
            nn.Dropout(config.temporal_dropout),
            nn.Linear(fused_dim, 1),
            nn.Softplus(),
        )

        # 4. Multi-horizon classification heads (7, 14, 21 days)
        n_horizons = len(config.forecast_horizons)
        self.horizon_head = nn.Sequential(
            nn.Dropout(config.temporal_dropout),
            nn.Linear(fused_dim, n_horizons),
        )

    def extract_timestep_features(self, patches_seq: Tensor) -> Tensor:
        """Extract spatial-spectral feature vectors for each timestep.

        Args:
            patches_seq: Tensor of shape [B, K, 1, D, H, W] or [B, K, D, H, W].

        Returns:
            Tensor of shape [B, K, d_fused].
        """
        if patches_seq.ndim == 5:
            # [B, K, D, H, W] -> add channel dimension: [B, K, 1, D, H, W]
            patches_seq = patches_seq.unsqueeze(2)

        b, k, c, d, h, w = patches_seq.shape
        # Flatten batch and sequence dimensions for batched backbone inference
        flat_patches = patches_seq.view(b * k, c, d, h, w)

        # Run through backbone feature extractor
        fused_features, _, _ = self.backbone.extract_features(flat_patches)

        # Reshape back to [B, K, d_fused]
        return fused_features.view(b, k, -1)

    def forward(
        self,
        patches_seq: Tensor,
        time_encodings: Tensor | None = None,
    ) -> dict[str, Tensor]:
        """Forward pass over multitemporal hyperspectral sequence.

        Args:
            patches_seq: [B, K, 1, D, H, W] sequence of patches.
            time_encodings: Optional [B, K, time_dim] temporal features.

        Returns:
            Dictionary containing:
            - logits: State class logits [B, num_classes]
            - severity: Continuous severity [B, 1]
            - forecast_days: Days-to-symptoms prediction [B, 1]
            - horizon_logits: Multi-horizon logits [B, len(horizons)] (7, 14, 21 days)
            - horizon_probs: Sigmoid horizon probabilities [B, len(horizons)]
            - temporal_features: Fused representation [B, fused_dim]
        """
        b, k = patches_seq.shape[0], patches_seq.shape[1]

        # 1. Spatial-spectral feature extraction: [B, K, d_backbone]
        spatial_spectral_seq = self.extract_timestep_features(patches_seq)

        # 2. Append time encodings
        if time_encodings is None:
            time_encodings = torch.zeros(
                (b, k, self.config.time_dim),
                dtype=spatial_spectral_seq.dtype,
                device=spatial_spectral_seq.device,
            )

        temporal_inputs = torch.cat([spatial_spectral_seq, time_encodings], dim=-1)

        # 3. Temporal sequence encoding
        seq_out, temp_pooled = self.temporal_encoder(temporal_inputs)

        # Latest spatial-spectral state (at time K)
        latest_spatial = spatial_spectral_seq[:, -1, :]

        # 4. Feature fusion
        if self.config.fusion_mode == "concat":
            fused = torch.cat([latest_spatial, temp_pooled], dim=-1)
        elif self.config.fusion_mode == "add":
            proj_spatial = self.proj_backbone(latest_spatial)
            fused = proj_spatial + temp_pooled
        elif self.config.fusion_mode == "gate":
            proj_spatial = self.proj_backbone(latest_spatial)
            gate = self.gate(torch.cat([latest_spatial, temp_pooled], dim=-1))
            fused = gate * proj_spatial + (1.0 - gate) * temp_pooled
        else:
            fused = torch.cat([latest_spatial, temp_pooled], dim=-1)

        fused = self.fusion_norm(fused)

        # 5. Prediction heads
        state_logits = self.state_head(fused)
        severity = self.severity_head(fused)
        forecast_days = self.forecast_head(fused)
        horizon_logits = self.horizon_head(fused)
        horizon_probs = torch.sigmoid(horizon_logits)

        return {
            "logits": state_logits,
            "severity": severity,
            "forecast_days": forecast_days,
            "horizon_logits": horizon_logits,
            "horizon_probs": horizon_probs,
            "temporal_features": fused,
            "sequence_features": seq_out,
        }
