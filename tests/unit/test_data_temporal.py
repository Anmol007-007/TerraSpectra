"""Unit tests for temporal labels, dataset, sequence processing, and date splitting."""

from __future__ import annotations

from datetime import date
import numpy as np
import pytest

from terraspectra.data.temporal import (
    DEFAULT_HORIZONS,
    TemporalHyperspectralDataset,
    TemporalPatchSpec,
    compute_time_encoding,
    generate_multi_horizon_labels,
    temporal_split_by_dates,
)


def test_generate_multi_horizon_labels() -> None:
    """Verify multi-horizon binary and continuous labels for 7, 14, 21 days."""
    # Crop at 5 days to symptoms: active for 7, 14, 21 days
    labels_5d = generate_multi_horizon_labels(5.0, horizons=[7, 14, 21])
    assert labels_5d.shape == (3,)
    assert np.allclose(labels_5d, [1.0, 1.0, 1.0])

    # Crop at 12 days to symptoms: active for 14, 21 days; inactive for 7 days
    labels_12d = generate_multi_horizon_labels(12.0, horizons=[7, 14, 21])
    assert np.allclose(labels_12d, [0.0, 1.0, 1.0])

    # Crop at 19 days to symptoms: active for 21 days only
    labels_19d = generate_multi_horizon_labels(19.0, horizons=[7, 14, 21])
    assert np.allclose(labels_19d, [0.0, 0.0, 1.0])

    # Healthy crop (e.g. 50 days or negative): inactive across all horizons
    labels_healthy = generate_multi_horizon_labels(50.0, horizons=[7, 14, 21])
    assert np.allclose(labels_healthy, [0.0, 0.0, 0.0])

    # Array batching
    batch_days = np.array([3.0, 10.0, 25.0])
    batch_labels = generate_multi_horizon_labels(batch_days, horizons=[7, 14, 21])
    assert batch_labels.shape == (3, 3)
    assert np.allclose(batch_labels[0], [1.0, 1.0, 1.0])
    assert np.allclose(batch_labels[1], [0.0, 1.0, 1.0])
    assert np.allclose(batch_labels[2], [0.0, 0.0, 0.0])


def test_compute_time_encoding() -> None:
    """Verify cyclical day-of-year and interval encodings."""
    dates = [date(2026, 6, 1), date(2026, 6, 8), date(2026, 6, 15)]
    enc = compute_time_encoding(dates, encoding_dim=4)
    assert enc.shape == (3, 4)
    # Sin and cos in [-1, 1]
    assert np.all(enc[:, :2] >= -1.0) and np.all(enc[:, :2] <= 1.0)
    # Interval delta increasing
    assert enc[1, 2] > enc[0, 2]
    assert enc[2, 2] > enc[1, 2]


def test_temporal_dataset_sequences_and_deltas() -> None:
    """Verify TemporalHyperspectralDataset with sequence stacking and deltas."""
    # Create 3 synthetic cubes [D=16, H=32, W=32]
    d, h, w = 16, 32, 32
    cubes = [
        np.ones((d, h, w), dtype=np.float32) * 0.5,
        np.ones((d, h, w), dtype=np.float32) * 0.4,
        np.ones((d, h, w), dtype=np.float32) * 0.3,
    ]

    specs = [
        TemporalPatchSpec(
            center_r=16,
            center_c=16,
            patch_size=11,
            dates=[date(2026, 6, 1), date(2026, 6, 8), date(2026, 6, 15)],
            state_label=1,
            severity=0.35,
            days_to_symptoms=14.0,
        ),
        TemporalPatchSpec(
            center_r=10,
            center_c=10,
            patch_size=11,
            dates=[date(2026, 6, 1), date(2026, 6, 8), date(2026, 6, 15)],
            state_label=0,
            severity=0.0,
            days_to_symptoms=50.0,
        ),
    ]

    ds = TemporalHyperspectralDataset(
        cubes=cubes,
        specs=specs,
        horizons=[7, 14, 21],
        temporal_pooling="none",
        compute_deltas=True,
    )

    assert len(ds) == 2
    sample = ds[0]

    # Stacking check: [K=3, 1, D=16, H=11, W=11]
    patch = sample["patch"]
    assert patch.shape == (3, 1, 16, 11, 11)

    # Deltas check: [K-1=2, D=16, H=11, W=11]
    deltas = sample["deltas"]
    assert deltas.shape == (2, 16, 11, 11)
    # 0.4 - 0.5 = -0.1
    assert np.allclose(deltas[0].numpy(), -0.1, atol=1e-5)

    # Multi-horizon labels check: 14 days -> [0.0, 1.0, 1.0]
    horizon_labels = sample["horizon_labels"]
    assert np.allclose(horizon_labels.numpy(), [0.0, 1.0, 1.0])


def test_temporal_dataset_pooling() -> None:
    """Verify temporal pooling modes: mean, max, last."""
    cubes = [
        np.full((8, 20, 20), 0.1, dtype=np.float32),
        np.full((8, 20, 20), 0.3, dtype=np.float32),
        np.full((8, 20, 20), 0.5, dtype=np.float32),
    ]
    spec = TemporalPatchSpec(
        center_r=10,
        center_c=10,
        patch_size=7,
        dates=[1, 2, 3],
        days_to_symptoms=10.0,
    )

    ds_mean = TemporalHyperspectralDataset(cubes, [spec], temporal_pooling="mean")
    patch_mean = ds_mean[0]["patch"]
    assert patch_mean.shape == (1, 1, 8, 7, 7)
    assert np.allclose(patch_mean.numpy(), 0.3, atol=1e-5)

    ds_last = TemporalHyperspectralDataset(cubes, [spec], temporal_pooling="last")
    patch_last = ds_last[0]["patch"]
    assert patch_last.shape == (1, 1, 8, 7, 7)
    assert np.allclose(patch_last.numpy(), 0.5, atol=1e-5)


def test_temporal_split_by_dates() -> None:
    """Verify temporal data splitting strictly chronologically."""
    specs = [
        TemporalPatchSpec(10, 10, 7, [date(2026, 5, 10)]),  # DOY ~130 -> Train
        TemporalPatchSpec(11, 11, 7, [date(2026, 5, 20)]),  # DOY ~140 -> Train
        TemporalPatchSpec(12, 12, 7, [date(2026, 6, 15)]),  # DOY ~166 -> Val
        TemporalPatchSpec(13, 13, 7, [date(2026, 7, 10)]),  # DOY ~191 -> Test
    ]

    train_idx, val_idx, test_idx = temporal_split_by_dates(
        specs,
        train_end_date=date(2026, 5, 31),
        val_end_date=date(2026, 6, 30),
    )

    assert train_idx == [0, 1]
    assert val_idx == [2]
    assert test_idx == [3]
