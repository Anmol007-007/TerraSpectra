"""Temporal multi-horizon labels, temporal dataset, and sequence processing.

Provides:
- Multi-horizon label generation for 7, 14, 21 days ahead.
- TemporalHyperspectralDataset serving sequences of K acquisitions.
- Sequence stacking, temporal pooling (mean, max, last), and inter-acquisition delta features.
- Sinusoidal and interval-based time encoding.
- Date-based temporal data splitting without lookahead leakage.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal

import numpy as np

try:
    import torch
    from torch import Tensor
    from torch.utils.data import Dataset
except ImportError:
    # Fallback mock for environments without PyTorch installed
    class Dataset:  # type: ignore[no-redef] # noqa: D101
        def __len__(self) -> int:  # noqa: D105
            raise NotImplementedError
        def __getitem__(self, idx: int) -> Any:  # noqa: D105, ANN401
            raise NotImplementedError

    class _TorchMock:  # noqa: D101
        long = "long"
        float32 = "float32"
        @staticmethod
        def from_numpy(arr: np.ndarray) -> np.ndarray:  # noqa: D102
            return arr
        @staticmethod
        def tensor(val: Any, dtype: Any = None) -> np.ndarray:  # noqa: D102, ANN401
            return np.array(val)
        @staticmethod
        def stack(tensors: list[Any], dim: int = 0) -> np.ndarray:  # noqa: D102, ANN401
            return np.stack(tensors, axis=dim)

    torch = _TorchMock()  # type: ignore[assignment]
    Tensor = Any  # type: ignore[misc,assignment]

from terraspectra.data.patches import extract_patch_with_padding

DEFAULT_HORIZONS: tuple[int, ...] = (7, 14, 21)


def generate_multi_horizon_labels(
    days_to_symptoms: float | np.ndarray,
    horizons: Sequence[int] = DEFAULT_HORIZONS,
    smooth_decay: bool = False,
) -> np.ndarray:
    """Generate multi-horizon binary or continuous blight risk labels.

    For each horizon h in horizons (e.g. 7, 14, 21 days):
    - Binary indicator: 1.0 if symptoms occur within h days (0 <= days_to_symptoms <= h),
      otherwise 0.0.
    - Smooth decay option: sigmoid/exponential decay weighting risk based on proximity.

    Args:
        days_to_symptoms: Estimated days until visible symptoms. Negative or >= 999
            indicates asymptomatic/healthy crop.
        horizons: Target forecast horizons in days (default: 7, 14, 21).
        smooth_decay: If True, returns continuous proximity score in [0, 1].

    Returns:
        Array of shape [..., len(horizons)] with float32 risk labels.
    """
    days = np.asarray(days_to_symptoms, dtype=np.float32)
    horizons_arr = np.asarray(horizons, dtype=np.float32)

    # Broadcast days against horizons
    # shape: days.shape + (len(horizons),)
    days_expanded = np.expand_dims(days, axis=-1)
    horizons_expanded = np.expand_dims(horizons_arr, axis=tuple(range(days.ndim)))

    if not smooth_decay:
        # Binary: active blight risk within horizon h
        # True if 0 <= days <= h (crop will develop symptoms within horizon days)
        active = (days_expanded >= 0.0) & (days_expanded <= horizons_expanded)
        return active.astype(np.float32)
    else:
        # Continuous risk score: 1.0 at 0 days, decay towards 0 at horizon h
        valid = (days_expanded >= 0.0) & (days_expanded <= horizons_expanded * 1.5)
        ratio = np.clip(days_expanded / np.maximum(horizons_expanded, 1e-5), 0.0, 1.5)
        risk = np.where(valid, np.exp(-1.5 * ratio), 0.0)
        return risk.astype(np.float32)


def compute_time_encoding(
    dates_or_doy: Sequence[date | datetime | int | float],
    reference_date: date | datetime | None = None,
    encoding_dim: int = 4,
) -> np.ndarray:
    """Compute sinusoidal day-of-year and normalized delta-time encodings.

    Args:
        dates_or_doy: Sequence of dates or day-of-year integers (1-365).
        reference_date: Optional baseline date to compute delta days from.
        encoding_dim: Output encoding dimension per timestamp (min 2: sin/cos DOY).

    Returns:
        Array of shape [K, encoding_dim] with float32 temporal features.
    """
    k = len(dates_or_doy)
    features = np.zeros((k, max(2, encoding_dim)), dtype=np.float32)

    doys = []
    delta_days = []
    base = reference_date

    for i, item in enumerate(dates_or_doy):
        if isinstance(item, (datetime, date)):
            doy = item.timetuple().tm_yday
            if base is None and i == 0:
                base = item
            diff = (item - base).days if base is not None else 0.0
        else:
            doy = float(item)
            diff = float(item)

        doys.append(doy)
        delta_days.append(diff)

    # 1. Cyclical seasonal encoding: sin/cos of day-of-year
    rad = 2.0 * np.pi * np.array(doys, dtype=np.float32) / 365.25
    features[:, 0] = np.sin(rad)
    features[:, 1] = np.cos(rad)

    # 2. Normalized inter-acquisition delta days
    if encoding_dim >= 3:
        deltas = np.array(delta_days, dtype=np.float32)
        # Normalize relative to 21-day forecast window
        features[:, 2] = deltas / 21.0

    if encoding_dim >= 4:
        # Step increment delta between consecutive acquisitions
        increments = np.zeros(k, dtype=np.float32)
        if k > 1:
            increments[1:] = np.diff(delta_days) / 7.0  # normalized to 1 week
        features[:, 3] = increments

    return features[:, :encoding_dim]


@dataclass
class TemporalPatchSpec:
    """Specification of a spatial-temporal sequence patch.

    Attributes:
        center_r: Center row index.
        center_c: Center column index.
        patch_size: Spatial patch height/width (e.g. 11).
        dates: Sequence of observation dates or day-of-year markers (length K).
        state_label: Overall disease state (0: healthy, 1: pre-symptomatic, 2: diseased).
        severity: Disease severity at latest observation date [0, 1].
        days_to_symptoms: Days remaining until visible blight symptoms.
        scene_ids: Sequence of scene identifiers for each acquisition.
        metadata: Optional dictionary with auxiliary fields.
    """

    center_r: int
    center_c: int
    patch_size: int
    dates: list[date | datetime | int]
    state_label: int = 0
    severity: float = 0.0
    days_to_symptoms: float = 21.0
    scene_ids: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def num_timesteps(self) -> int:
        """Return the number of observation dates."""
        return len(self.dates)


class TemporalHyperspectralDataset(Dataset):
    """PyTorch Dataset serving sequences of K hyperspectral cube patches.

    Returns:
    - Sequence of spatial-spectral patches [K, 1, D, H, W] or pooled [1, D, H, W].
    - Inter-acquisition spectral delta features [K-1, D, H, W] if compute_deltas=True.
    - Sinusoidal & interval time encodings [K, d_time].
    - Multi-horizon risk labels [len(horizons)] for 7, 14, 21 days ahead.
    """

    def __init__(
        self,
        cubes: Sequence[np.ndarray],  # Sequence of K cubes each [D, H, W]
        specs: Sequence[TemporalPatchSpec],
        horizons: Sequence[int] = DEFAULT_HORIZONS,
        temporal_pooling: Literal["none", "mean", "max", "last"] = "none",
        compute_deltas: bool = True,
        time_encoding_dim: int = 4,
        transform: Callable[[np.ndarray], np.ndarray] | None = None,
    ) -> None:
        if len(cubes) == 0:
            raise ValueError("cubes sequence must contain at least 1 hyperspectral cube")

        self.cubes = list(cubes)
        self.k = len(self.cubes)
        self.specs = list(specs)
        self.horizons = tuple(horizons)
        self.temporal_pooling = temporal_pooling
        self.compute_deltas = compute_deltas
        self.time_encoding_dim = time_encoding_dim
        self.transform = transform

    def __len__(self) -> int:
        """Return the number of temporal patch specifications."""
        return len(self.specs)

    def __getitem__(self, idx: int) -> dict[str, Any]:
        """Extract a multitemporal patch sequence with delta and time features."""
        spec = self.specs[idx]

        # 1. Extract patch for each acquisition in sequence: [K, D, H, W]
        patches_list: list[np.ndarray] = []
        for cube in self.cubes:
            patch = extract_patch_with_padding(
                cube,
                center_r=spec.center_r,
                center_c=spec.center_c,
                patch_size=spec.patch_size,
            )
            if self.transform is not None:
                patch = self.transform(patch)
            patches_list.append(patch.astype(np.float32))

        # Stack into [K, D, H, W]
        seq_patches = np.stack(patches_list, axis=0)  # [K, D, H, W]

        # 2. Compute delta features: [K-1, D, H, W]
        if self.compute_deltas and self.k > 1:
            deltas = np.diff(seq_patches, axis=0)  # [K-1, D, H, W]
        else:
            delta_shape = (0, seq_patches.shape[1], spec.patch_size, spec.patch_size)
            deltas = np.zeros(delta_shape, dtype=np.float32)

        # 3. Apply temporal pooling if requested
        if self.temporal_pooling == "mean":
            pooled = np.mean(seq_patches, axis=0, keepdims=True)  # [1, D, H, W]
            patch_tensor = pooled[:, None, ...]  # [1, 1, D, H, W]
        elif self.temporal_pooling == "max":
            pooled = np.max(seq_patches, axis=0, keepdims=True)
            patch_tensor = pooled[:, None, ...]
        elif self.temporal_pooling == "last":
            pooled = seq_patches[-1:, ...]  # [1, D, H, W]
            patch_tensor = pooled[:, None, ...]
        else:
            # "none": [K, 1, D, H, W]
            patch_tensor = seq_patches[:, None, ...]  # [K, 1, D, H, W]

        # 4. Compute time encodings: [K, time_encoding_dim]
        time_feats = compute_time_encoding(spec.dates, encoding_dim=self.time_encoding_dim)

        # 5. Multi-horizon labels: [len(horizons)]
        horizon_labels = generate_multi_horizon_labels(
            days_to_symptoms=spec.days_to_symptoms,
            horizons=self.horizons,
        )

        return {
            "patch": torch.from_numpy(patch_tensor),
            "deltas": torch.from_numpy(deltas),
            "time_encodings": torch.from_numpy(time_feats),
            "state": torch.tensor(spec.state_label, dtype=torch.long),
            "severity": torch.tensor(spec.severity, dtype=torch.float32),
            "days_to_symptoms": torch.tensor(spec.days_to_symptoms, dtype=torch.float32),
            "horizon_labels": torch.from_numpy(horizon_labels),
            "center": torch.tensor([spec.center_r, spec.center_c], dtype=torch.long),
            "num_timesteps": self.k,
        }


def temporal_split_by_dates(
    specs: Sequence[TemporalPatchSpec],
    train_end_date: date | datetime | int,
    val_end_date: date | datetime | int,
) -> tuple[list[int], list[int], list[int]]:
    """Partition temporal patch specifications into train, val, and test splits by date.

    Ensures zero temporal lookahead leakage:
    - Train: latest acquisition date <= train_end_date
    - Validation: train_end_date < latest acquisition date <= val_end_date
    - Test: latest acquisition date > val_end_date

    Args:
        specs: List of temporal patch specifications.
        train_end_date: Cutoff date/doy for training set.
        val_end_date: Cutoff date/doy for validation set.

    Returns:
        Tuple of (train_indices, val_indices, test_indices).
    """
    train_idx: list[int] = []
    val_idx: list[int] = []
    test_idx: list[int] = []

    for i, spec in enumerate(specs):
        if not spec.dates:
            train_idx.append(i)
            continue

        latest_date = spec.dates[-1]

        # Convert to uniform comparison key
        if isinstance(latest_date, (datetime, date)):
            d_val = latest_date.toordinal()
        else:
            d_val = float(latest_date)

        if isinstance(train_end_date, (datetime, date)):
            t_cut = train_end_date.toordinal()
        else:
            t_cut = float(train_end_date)

        if isinstance(val_end_date, (datetime, date)):
            v_cut = val_end_date.toordinal()
        else:
            v_cut = float(val_end_date)

        if d_val <= t_cut:
            train_idx.append(i)
        elif d_val <= v_cut:
            val_idx.append(i)
        else:
            test_idx.append(i)

    return train_idx, val_idx, test_idx
