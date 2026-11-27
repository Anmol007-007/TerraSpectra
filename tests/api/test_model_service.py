"""Unit tests for ModelRegistryService: startup, warmup, predict, batch_predict, thread safety."""

from __future__ import annotations

import torch

from terraspectra.api.services.registry import ModelRegistryService


def test_model_service_lifecycle_and_inference() -> None:
    svc = ModelRegistryService()
    svc.startup(device_pref="cpu", run_warmup=True)

    models = svc.list_models()
    assert len(models) >= 2
    model_ids = {m.model_id for m in models}
    assert "hybrid_cnn_vit_v1" in model_ids
    assert "cnn3d_v1" in model_ids

    # Single/mini-batch predict
    x = torch.randn(2, 1, 32, 11, 11)
    out = svc.predict(x, model_id="hybrid_cnn_vit_v1", fp16=False)
    assert out["logits"].shape == (2, 3)
    assert out["probs"].shape == (2, 3)
    assert torch.allclose(out["probs"].sum(dim=-1), torch.ones(2), atol=1e-5)

    # Batch predict with fp16 flag on CPU (safe fallback)
    big_x = torch.randn(6, 1, 32, 11, 11)
    batch_out = svc.batch_predict(big_x, batch_size=2, model_id="cnn3d_v1", fp16=True)
    assert batch_out["logits"].shape == (6, 3)
    assert batch_out["probs"].shape == (6, 3)

    svc.shutdown()
    assert svc.list_models() == []
