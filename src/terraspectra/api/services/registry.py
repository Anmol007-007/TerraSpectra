"""Thread-safe model registry, checkpoint loading, warmup, and inference service."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

import torch
import torch.nn as nn
import torch.nn.functional as F

from terraspectra import __version__
from terraspectra.api.schemas import ModelInfo
from terraspectra.core.device import select_device
from terraspectra.core.settings import settings
from terraspectra.models.cnn3d import CNN3DClassifier, CNN3DConfig
from terraspectra.models.hybrid import HybridCNNViT, HybridConfig

logger = logging.getLogger("terraspectra.api.registry")


class LoadedModelEntry:
    """Container for a loaded PyTorch model and its metadata."""

    def __init__(
        self,
        model_id: str,
        arch: str,
        version: str,
        model: nn.Module,
        input_shape: tuple[int, int, int, int, int],
        device: torch.device,
    ) -> None:
        self.model_id = model_id
        self.arch = arch
        self.version = version
        self.model = model
        self.input_shape = input_shape
        self.device = device
        self.warmed_up = False


class ModelRegistryService:
    """Thread-safe singleton service managing loaded models and GPU/CPU inference."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._models: dict[str, LoadedModelEntry] = {}
        self._default_model_id: str = "hybrid_cnn_vit_v1"
        self._device: torch.device = torch.device("cpu")
        self._models_dir: Path | None = None

    @property
    def device(self) -> torch.device:
        """Active compute device."""
        return self._device

    def startup(
        self,
        models_dir: Path | None = None,
        device_pref: str | None = None,
        run_warmup: bool = True,
        force: bool = False,
    ) -> None:
        """Load models/checkpoints at application startup and optionally run warmup."""
        with self._lock:
            target_device = torch.device(select_device(device_pref or settings.device))
            target_dir = models_dir or settings.models_dir
            if (
                not force
                and self._models
                and self._device == target_device
                and self._models_dir == target_dir
            ):
                return
            self._device = target_device
            self._models_dir = target_dir

            # 1. Load primary HybridCNNViT model
            hybrid_cfg = HybridConfig(depth=32, patch_size=11, num_classes=3)
            hybrid_model = HybridCNNViT(hybrid_cfg).to(self._device)
            self._try_load_checkpoint(
                hybrid_model,
                [target_dir / "hybrid_best.pt", target_dir / "terraspectra_v0.2.0.pt"],
            )
            hybrid_model.eval()
            self._models["hybrid_cnn_vit_v1"] = LoadedModelEntry(
                model_id="hybrid_cnn_vit_v1",
                arch="HybridCNNViT",
                version=__version__,
                model=hybrid_model,
                input_shape=(1, 1, 32, 11, 11),
                device=self._device,
            )

            # 2. Load lightweight 3D-CNN baseline model
            cnn_cfg = CNN3DConfig(depth=32, patch_size=11, num_classes=3)
            cnn_model = CNN3DClassifier(cnn_cfg).to(self._device)
            self._try_load_checkpoint(cnn_model, [target_dir / "best_model.pt"])
            cnn_model.eval()
            self._models["cnn3d_v1"] = LoadedModelEntry(
                model_id="cnn3d_v1",
                arch="CNN3DClassifier",
                version=__version__,
                model=cnn_model,
                input_shape=(1, 1, 32, 11, 11),
                device=self._device,
            )

            self._default_model_id = "hybrid_cnn_vit_v1"

            if run_warmup:
                for mid in list(self._models.keys()):
                    self.warmup(mid)

            logger.info(
                "ModelRegistryService started device=%s loaded_models=%d",
                self._device,
                len(self._models),
            )

    def _try_load_checkpoint(self, model: nn.Module, candidates: list[Path]) -> bool:
        """Attempt to load weights from the first existing checkpoint path."""
        for ckpt in candidates:
            if ckpt.exists():
                try:
                    state = torch.load(ckpt, map_location=self._device, weights_only=True)
                    sd = state["state_dict"] if isinstance(state, dict) and "state_dict" in state else state
                    if isinstance(state, dict) and "model_state_dict" in state:
                        sd = state["model_state_dict"]
                    model.load_state_dict(sd, strict=False)
                    logger.info("Loaded checkpoint from %s", ckpt)
                    return True
                except Exception as exc:
                    logger.warning("Failed loading checkpoint %s: %s", ckpt, exc)
        return False

    def warmup(self, model_id: str | None = None) -> None:
        """Run a dummy forward pass to initialize kernels and caches."""
        with self._lock:
            entry = self._resolve_entry(model_id)
            dummy = torch.zeros(entry.input_shape, dtype=torch.float32, device=entry.device)
            with torch.no_grad():
                _ = entry.model(dummy)
            entry.warmed_up = True

    def _resolve_entry(self, model_id: str | None) -> LoadedModelEntry:
        mid = model_id or self._default_model_id
        if mid not in self._models:
            raise KeyError(f"Model '{mid}' is not loaded. Available: {list(self._models.keys())}")
        return self._models[mid]

    def list_models(self) -> list[ModelInfo]:
        """Return metadata for all loaded models."""
        with self._lock:
            return [
                ModelInfo(
                    model_id=e.model_id,
                    arch=e.arch,
                    version=e.version,
                    device=str(e.device),
                    loaded=True,
                    fp16=e.device.type == "cuda",
                    input_shape=list(e.input_shape),
                )
                for e in self._models.values()
            ]

    def predict(
        self,
        inputs: torch.Tensor,
        model_id: str | None = None,
        fp16: bool = False,
    ) -> dict[str, torch.Tensor]:
        """Thread-safe single or mini-batch forward inference wrapper.

        Args:
            inputs: Volumetric tensor [B, 1, D, H, W].
            model_id: Optional target model ID.
            fp16: Enable half-precision autocast when supported.

        Returns:
            Dictionary containing `logits`, `probs`, and optional `severity`/`days_to_symptoms`.
        """
        with self._lock:
            entry = self._resolve_entry(model_id)
            entry.model.eval()
            x = inputs.to(entry.device, dtype=torch.float32)

            use_autocast = fp16 and entry.device.type == "cuda"
            with torch.no_grad():
                if use_autocast:
                    with torch.autocast(device_type="cuda", dtype=torch.float16):
                        out = entry.model(x)
                elif fp16 and entry.device.type == "cpu":
                    # Safe CPU bfloat16/float32 fallback without failing on unsupported ops
                    out = entry.model(x)
                else:
                    out = entry.model(x)

            if isinstance(out, dict):
                logits = out["logits"].float()
                result: dict[str, torch.Tensor] = {
                    "logits": logits,
                    "probs": F.softmax(logits, dim=-1),
                }
                if "severity" in out:
                    result["severity"] = out["severity"].float()
                if "days_to_symptoms" in out:
                    result["days_to_symptoms"] = out["days_to_symptoms"].float()
                return result

            logits = out.float()
            return {"logits": logits, "probs": F.softmax(logits, dim=-1)}

    def batch_predict(
        self,
        inputs: torch.Tensor,
        batch_size: int = 32,
        model_id: str | None = None,
        fp16: bool = False,
    ) -> dict[str, torch.Tensor]:
        """Run inference over a large tensor in memory-bounded mini-batches."""
        n = inputs.shape[0]
        if n == 0:
            return {"logits": torch.empty((0, 3)), "probs": torch.empty((0, 3))}

        outputs: list[dict[str, torch.Tensor]] = []
        for start in range(0, n, batch_size):
            chunk = inputs[start : start + batch_size]
            outputs.append(self.predict(chunk, model_id=model_id, fp16=fp16))

        merged: dict[str, torch.Tensor] = {}
        for key in outputs[0]:
            merged[key] = torch.cat([o[key].cpu() for o in outputs], dim=0)
        return merged

    def shutdown(self) -> None:
        """Release loaded models and clear GPU memory caches."""
        with self._lock:
            self._models.clear()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()


model_service = ModelRegistryService()
