"""Unit tests for model packaging, TorchScript tracing, and ONNX export."""

import tempfile
from pathlib import Path

import pytest
import torch
import torch.nn as nn

from terraspectra.models.cnn3d import CNN3DClassifier, CNN3DConfig
from terraspectra.models.export import (
    export_to_onnx,
    export_to_torchscript,
    load_model_package,
    save_model_package,
)


def test_save_and_load_model_package() -> None:
    config = CNN3DConfig(depth=16, patch_size=7, num_classes=3)
    model = CNN3DClassifier(config)

    with tempfile.TemporaryDirectory() as tmp_dir:
        pkg_file = Path(tmp_dir) / "test_package.pt"
        saved = save_model_package(
            model=model,
            config=config,
            output_path=pkg_file,
            arch_name="cnn3d_v1",
            metadata={"test_tag": "v0.2.0-unit"},
        )
        assert saved.exists()

        # Reconstruct and load
        loaded_model, meta = load_model_package(saved)
        assert isinstance(loaded_model, CNN3DClassifier)
        assert meta["version"] == "0.2.0"
        assert meta["metadata"]["test_tag"] == "v0.2.0-unit"

        # Compare outputs in eval mode
        model.eval()
        x = torch.randn(2, 1, 16, 7, 7)
        with torch.no_grad():
            out_orig = model(x)["logits"]
            out_loaded = loaded_model(x)["logits"]
            assert torch.allclose(out_orig, out_loaded, atol=1e-5)


def test_torchscript_export() -> None:
    config = CNN3DConfig(depth=16, patch_size=7, num_classes=3)
    model = CNN3DClassifier(config)
    example_input = torch.randn(2, 1, 16, 7, 7)

    with tempfile.TemporaryDirectory() as tmp_dir:
        ts_file = Path(tmp_dir) / "model_traced.pt"
        saved = export_to_torchscript(
            model=model,
            example_input=example_input,
            output_path=ts_file,
            strict_trace=False,
        )
        assert saved.exists()

        # Reload TorchScript
        loaded_ts = torch.jit.load(str(saved))
        with torch.no_grad():
            out_ts = loaded_ts(example_input)["logits"]
            out_py = model(example_input)["logits"]
            assert torch.allclose(out_ts, out_py, atol=1e-4)


def test_onnx_export() -> None:
    config = CNN3DConfig(depth=16, patch_size=7, num_classes=3)
    model = CNN3DClassifier(config)
    example_input = torch.randn(1, 1, 16, 7, 7)

    with tempfile.TemporaryDirectory() as tmp_dir:
        onnx_file = Path(tmp_dir) / "model.onnx"
        saved = export_to_onnx(
            model=model,
            example_input=example_input,
            output_path=onnx_file,
        )
        if saved is not None:
            assert saved.exists()
            assert saved.stat().st_size > 0
        else:
            # Graceful fallback when ONNX environment optional package is absent
            assert not onnx_file.exists()
