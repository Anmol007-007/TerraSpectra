"""Model export pipeline: Package serialization, TorchScript tracing, and ONNX export."""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any, Optional

import torch
import torch.nn as nn

logger = logging.getLogger(__name__)

from terraspectra.core.paths import ensure_dir
from terraspectra.models.registry import model_registry


# ---------------------------------------------------------------------------
# 1. Self-Contained Model Packaging (State Dict + Config + Metadata)
# ---------------------------------------------------------------------------

def save_model_package(
    model: nn.Module,
    config: Any,
    output_path: Path | str,
    arch_name: str = "cnn3d_v1",
    metadata: Optional[dict[str, Any]] = None,
) -> Path:
    """Save self-contained checkpoint containing weights, config, and deployment metadata.

    Args:
        model: PyTorch model module.
        config: Dataclass or dictionary of model hyperparameters.
        output_path: Destination path (.pt or .tar).
        arch_name: Identifier in model_registry.
        metadata: Optional deployment notes, training date, commit hash.

    Returns:
        Path to saved package.
    """
    out_file = Path(output_path)
    ensure_dir(out_file.parent)

    conf_dict = asdict(config) if is_dataclass(config) else dict(config)

    package = {
        "version": "0.2.0",
        "arch_name": arch_name,
        "config": conf_dict,
        "state_dict": {k: v.cpu() for k, v in model.state_dict().items()},
        "metadata": metadata or {},
    }

    torch.save(package, out_file)
    return out_file


def load_model_package(
    package_path: Path | str,
    map_location: str | torch.device = "cpu",
) -> tuple[nn.Module, dict[str, Any]]:
    """Reconstruct model architecture from saved package and restore weights.

    Args:
        package_path: Path to package file.
        map_location: Device to load tensors onto.

    Returns:
        Tuple of (reconstructed_model, package_metadata).
    """
    p_path = Path(package_path)
    if not p_path.exists():
        raise FileNotFoundError(f"Model package not found at: {p_path}")

    pkg = torch.load(p_path, map_location=map_location)
    arch_name = pkg.get("arch_name", "cnn3d_v1")
    conf_dict = pkg.get("config", {})

    # Reconstruct from registry
    cls = model_registry.get(arch_name)
    # Instantiate config if config class available
    if hasattr(cls, "config_class"):
        cfg = cls.config_class(**conf_dict)
        model = cls(cfg)
    else:
        try:
            model = cls(**conf_dict)
        except TypeError:
            # Fallback for dataclass-expecting constructors
            model = cls(conf_dict)

    model.load_state_dict(pkg["state_dict"])
    model.eval()
    return model, pkg


# ---------------------------------------------------------------------------
# 2. TorchScript Export
# ---------------------------------------------------------------------------

def export_to_torchscript(
    model: nn.Module,
    example_input: torch.Tensor,
    output_path: Path | str,
    strict_trace: bool = False,
    check_tolerance: float = 1e-4,
) -> Path:
    """Export model to optimized TorchScript format via tracing.

    Args:
        model: PyTorch model.
        example_input: Sample input tensor matching expected inference shape.
        output_path: Destination .pt file path.
        strict_trace: Whether to enforce strict JIT tracing.
        check_tolerance: Absolute difference threshold comparing outputs.

    Returns:
        Path to saved TorchScript model.
    """
    out_file = Path(output_path)
    ensure_dir(out_file.parent)
    model.eval()

    device = example_input.device
    model.to(device)

    with torch.no_grad():
        orig_out = model(example_input)
        orig_tensor = orig_out["logits"] if isinstance(orig_out, dict) else orig_out

        traced = torch.jit.trace(model, example_input, strict=strict_trace)
        script_out = traced(example_input)
        script_tensor = script_out["logits"] if isinstance(script_out, dict) else script_out

        # Verification
        max_diff = torch.max(torch.abs(orig_tensor - script_tensor)).item()
        if max_diff > check_tolerance:
            raise ValueError(
                f"TorchScript output diverges from PyTorch model (max diff: {max_diff:.6f} > {check_tolerance})"
            )

        traced.save(str(out_file))

    return out_file


# ---------------------------------------------------------------------------
# 3. ONNX Export
# ---------------------------------------------------------------------------

class ONNXWrapper(nn.Module):
    """Wraps multi-task dict output models into single logits tensor for standard ONNX runtimes."""

    def __init__(self, model: nn.Module) -> None:
        super().__init__()
        self.model = model

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = self.model(x)
        return out["logits"] if isinstance(out, dict) else out


def export_to_onnx(
    model: nn.Module,
    example_input: torch.Tensor,
    output_path: Path | str,
    opset_version: int = 14,
) -> Optional[Path]:
    """Attempt model export to ONNX with dynamic batch and spatial dimensions.

    Args:
        model: PyTorch model.
        example_input: Sample input tensor [B, 1, D, H, W].
        output_path: Destination .onnx file path.
        opset_version: ONNX operator set version (default: 14).

    Returns:
        Path to exported ONNX model if successful, or None if onnx package is unavailable.
    """
    out_file = Path(output_path)
    ensure_dir(out_file.parent)
    model.eval()

    try:
        import onnx  # noqa: F401
    except (ImportError, ModuleNotFoundError):
        return None

    try:
        wrapper = ONNXWrapper(model)
        wrapper.eval()

        input_names = ["spectral_cube"]
        output_names = ["class_logits"]

        dynamic_axes = {
            "spectral_cube": {0: "batch_size", 3: "height", 4: "width"},
            "class_logits": {0: "batch_size"},
        }

        torch.onnx.export(
            wrapper,
            example_input,
            str(out_file),
            export_params=True,
            opset_version=opset_version,
            do_constant_folding=True,
            input_names=input_names,
            output_names=output_names,
            dynamic_axes=dynamic_axes,
        )

        return out_file
    except Exception as err:
        logger.warning("ONNX model export failed: %s", err, exc_info=True)
        return None
