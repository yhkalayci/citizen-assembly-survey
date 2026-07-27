"""Weighted L1 prediction with a protected focal-attribute match."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ca_analysis.structural import ChoiceData, fit_weighted, scores


def protected_directions(data: ChoiceData, focal_attribute: str) -> np.ndarray:
    """Return +1/-1 for a unique exact focal match and zero otherwise."""
    if focal_attribute not in data.features:
        raise ValueError(
            f"Focal attribute {focal_attribute!r} is unavailable"
        )
    index = data.features.index(focal_attribute)
    candidate1_matches = np.isclose(
        data.distance1[:, index], 0.0, atol=1e-12, rtol=0.0
    )
    candidate2_matches = np.isclose(
        data.distance2[:, index], 0.0, atol=1e-12, rtol=0.0
    )
    directions = np.zeros(len(data.y), dtype=np.int8)
    directions[candidate1_matches & ~candidate2_matches] = 1
    directions[candidate2_matches & ~candidate1_matches] = -1
    return directions


@dataclass(frozen=True)
class ProtectedL1Predictor:
    """Use a unique focal match first and Weighted L1 otherwise."""

    features: tuple[str, ...]
    weights: np.ndarray
    focal_attribute: str

    def __post_init__(self) -> None:
        weights = np.asarray(self.weights, dtype=float)
        if weights.shape != (len(self.features),):
            raise ValueError("Weights must align one-to-one with features")
        if not np.isfinite(weights).all() or (weights < 0.0).any():
            raise ValueError("Weighted L1 coefficients must be finite and nonnegative")
        if self.focal_attribute not in self.features:
            raise ValueError("Focal attribute must be among the fitted features")
        object.__setattr__(self, "weights", weights.copy())

    def _validate(self, data: ChoiceData) -> None:
        if tuple(data.features) != self.features:
            raise ValueError("Prediction features differ from fitted features")

    def base_scores(self, data: ChoiceData) -> np.ndarray:
        """Return the unchanged Weighted L1 scores."""
        self._validate(data)
        return scores(data, "weighted", self.weights)

    def directions(self, data: ChoiceData) -> np.ndarray:
        self._validate(data)
        return protected_directions(data, self.focal_attribute)

    def decision_function(self, data: ChoiceData) -> np.ndarray:
        """Return protected scores, preserving L1 exactly on fallback rows."""
        base = self.base_scores(data)
        directions = self.directions(data)
        protected = directions != 0
        result = base.copy()
        # Only the sign is overridden. Preserve the L1 score magnitude, with a
        # tiny non-tie floor for the rare case of exact cancellation.
        magnitude = np.maximum(np.abs(base[protected]), 1e-9)
        result[protected] = directions[protected] * magnitude
        return result


@dataclass(frozen=True)
class ProtectedL1Trainer:
    """Fit the same nonnegative Weighted L1 coefficients as the legacy metric."""

    focal_attribute: str
    penalty: float = 0.01

    def fit(
        self,
        data: ChoiceData,
        train_mask: np.ndarray,
    ) -> ProtectedL1Predictor:
        mask = np.asarray(train_mask, dtype=bool)
        if mask.shape != data.y.shape:
            raise ValueError("Training mask must align with choice rows")
        if not mask.any():
            raise ValueError("Training mask is empty")
        weights = fit_weighted(data, mask, penalty=self.penalty)
        return ProtectedL1Predictor(
            features=tuple(data.features),
            weights=weights,
            focal_attribute=self.focal_attribute,
        )
