"""Unit tests for training improvements: Cosine restarts, SWA, Mixup, robust losses, and checkpoint averaging."""

from __future__ import annotations

import tempfile
from pathlib import Path

import torch
import torch.nn as nn

from terraspectra.training.training_improvements import (
    HardNegativeFocalLoss,
    RobustSymmetricCrossEntropyLoss,
    SWAManager,
    average_checkpoints,
    create_cosine_restarts_scheduler,
    mixup_criterion,
    mixup_spectral_data,
)


def test_cosine_restarts_scheduler() -> None:
    p = nn.Parameter(torch.randn(2, 2))
    opt = torch.optim.SGD([p], lr=0.1)
    sched = create_cosine_restarts_scheduler(opt, t_0=5, t_mult=1)

    lrs = []
    for _ in range(10):
        lrs.append(sched.get_last_lr()[0])
        sched.step()

    assert len(lrs) == 10
    assert lrs[0] == 0.1
    # Restarts happen periodically
    assert any(lrs[i] > lrs[i - 1] for i in range(1, len(lrs)))


def test_swa_manager() -> None:
    model = nn.Linear(4, 2)
    manager = SWAManager(model, swa_start_epoch=2, swa_lr=0.01)
    opt = torch.optim.SGD(model.parameters(), lr=0.1)
    manager.setup_scheduler(opt)

    # Before SWA epoch
    updated_0 = manager.on_epoch_end(0, model)
    assert not updated_0

    # At SWA epoch: simulate an optimizer step before scheduler step
    loss = model(torch.randn(2, 4)).sum()
    loss.backward()
    opt.step()

    updated_2 = manager.on_epoch_end(2, model)
    assert updated_2

    avg_model = manager.get_averaged_model()
    assert avg_model is not None


def test_mixup_spectral_data() -> None:
    x = torch.randn(4, 1, 16, 7, 7)
    y = torch.tensor([0, 1, 2, 0])

    mixed_x, y_a, y_b, lam = mixup_spectral_data(x, y, alpha=0.5)

    assert mixed_x.shape == x.shape
    assert 0.0 <= lam <= 1.0

    criterion = nn.CrossEntropyLoss()
    pred = torch.randn(4, 3)
    loss = mixup_criterion(criterion, pred, y_a, y_b, lam)
    assert loss > 0.0


def test_robust_symmetric_cross_entropy() -> None:
    loss_fn = RobustSymmetricCrossEntropyLoss(alpha=1.0, beta=0.5, num_classes=3)
    logits = torch.randn(4, 3, requires_grad=True)
    targets = torch.tensor([0, 1, 2, 1])

    loss = loss_fn(logits, targets)
    assert loss > 0.0
    loss.backward()
    assert logits.grad is not None


def test_hard_negative_focal_loss() -> None:
    loss_fn = HardNegativeFocalLoss(gamma=2.0, top_k_ratio=0.5)
    logits = torch.randn(6, 3, requires_grad=True)
    targets = torch.tensor([0, 1, 2, 0, 1, 2])

    loss = loss_fn(logits, targets)
    assert loss > 0.0
    loss.backward()
    assert logits.grad is not None


def test_average_checkpoints() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_p = Path(tmpdir)
        m1 = nn.Linear(2, 2)
        m2 = nn.Linear(2, 2)

        # Set specific weights
        with torch.no_grad():
            m1.weight.fill_(1.0)
            m2.weight.fill_(3.0)

        p1 = tmp_p / "ckpt1.pt"
        p2 = tmp_p / "ckpt2.pt"
        torch.save({"model_state_dict": m1.state_dict()}, p1)
        torch.save({"model_state_dict": m2.state_dict()}, p2)

        out_ckpt = tmp_p / "avg.pt"
        avg_weights = average_checkpoints([p1, p2], out_ckpt)

        # Expected average of 1.0 and 3.0 is 2.0
        assert torch.allclose(avg_weights["weight"], torch.full_like(m1.weight, 2.0))
        assert out_ckpt.exists()
