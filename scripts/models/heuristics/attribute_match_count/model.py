"""Unweighted participant-candidate attribute-match-count predictor."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar


def _profiles(
    frame: pd.DataFrame,
    attributes: tuple[str, ...],
    label: str,
) -> pd.DataFrame:
    missing = [attribute for attribute in attributes if attribute not in frame]
    if missing:
        raise ValueError(f"{label} profiles are missing attributes: {missing}")
    result = frame.loc[:, list(attributes)].reset_index(drop=True).copy()
    if result.isna().any().any() or result.astype(str).eq("").any().any():
        raise ValueError(f"{label} profiles must be complete")
    return result


def attribute_match_differences(
    participant_profiles: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attributes: tuple[str, ...],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return A matches, B matches, and A-minus-B match counts."""
    if not attributes:
        raise ValueError("At least one attribute is required")
    participant = _profiles(
        participant_profiles,
        attributes,
        "participant",
    )
    alternative_a = _profiles(candidate_a, attributes, "candidate a")
    alternative_b = _profiles(candidate_b, attributes, "candidate b")
    if not (
        len(participant) == len(alternative_a) == len(alternative_b)
    ):
        raise ValueError("All profiles must contain the same rows")
    participant_values = participant.astype(str).to_numpy()
    a_matches = (
        alternative_a.astype(str).to_numpy() == participant_values
    ).sum(axis=1)
    b_matches = (
        alternative_b.astype(str).to_numpy() == participant_values
    ).sum(axis=1)
    return a_matches, b_matches, a_matches - b_matches


def fit_count_scale(
    match_differences: np.ndarray,
    outcomes: Sequence[int] | np.ndarray,
) -> float:
    """Fit one nonnegative confidence scale without changing hard choices."""
    differences = np.asarray(match_differences, dtype=float)
    y = np.asarray(outcomes, dtype=int)
    if differences.shape != y.shape:
        raise ValueError("Match differences and outcomes must align")
    if not np.isfinite(differences).all() or not np.isin(y, [0, 1]).all():
        raise ValueError("Training inputs must be finite and binary")
    if not np.any(differences):
        return 0.0
    signed = 2 * y - 1
    result = minimize_scalar(
        lambda scale: float(
            np.logaddexp(0.0, -signed * differences * scale).mean()
        ),
        bounds=(0.0, 20.0),
        method="bounded",
        options={"xatol": 1e-10},
    )
    if not result.success or not np.isfinite(result.x):
        raise RuntimeError("Attribute-match-count calibration failed")
    return float(result.x)


@dataclass(frozen=True)
class AttributeMatchCountPredictor:
    """Choose the candidate with more participant-matching attributes."""

    attributes: tuple[str, ...]
    confidence_scale: float

    def counts(
        self,
        participant_profiles: pd.DataFrame,
        candidate_a: pd.DataFrame,
        candidate_b: pd.DataFrame,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        return attribute_match_differences(
            participant_profiles,
            candidate_a,
            candidate_b,
            self.attributes,
        )

    def decision_function(
        self,
        participant_profiles: pd.DataFrame,
        candidate_a: pd.DataFrame,
        candidate_b: pd.DataFrame,
    ) -> np.ndarray:
        _, _, differences = self.counts(
            participant_profiles,
            candidate_a,
            candidate_b,
        )
        return differences.astype(float) * self.confidence_scale


@dataclass(frozen=True)
class AttributeMatchCountTrainer:
    """Fit the probability scale for the fixed equal-count rule."""

    attributes: tuple[str, ...]

    def fit(
        self,
        participant_profiles: pd.DataFrame,
        candidate_a: pd.DataFrame,
        candidate_b: pd.DataFrame,
        outcomes: Sequence[int] | np.ndarray,
    ) -> AttributeMatchCountPredictor:
        _, _, differences = attribute_match_differences(
            participant_profiles,
            candidate_a,
            candidate_b,
            self.attributes,
        )
        scale = fit_count_scale(differences, outcomes)
        return AttributeMatchCountPredictor(
            attributes=self.attributes,
            confidence_scale=scale,
        )
