"""Single-attribute participant-match rule with random fallback."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
import pandas as pd

from models.heuristics.amce_ordered_tree.model import fit_confidence_scale


def single_attribute_directions(
    participant_profiles: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attribute: str,
) -> np.ndarray:
    """Return +1/-1 for a unique match and 0 for a random fallback."""
    if attribute not in participant_profiles:
        return np.zeros(len(participant_profiles), dtype=np.int8)
    if attribute not in candidate_a or attribute not in candidate_b:
        raise ValueError("Focal attribute must be present in all profile roles")
    if not (
        len(participant_profiles) == len(candidate_a) == len(candidate_b)
    ):
        raise ValueError("All profiles must contain the same rows")
    participant = participant_profiles[attribute].astype(str).to_numpy()
    a_matches = candidate_a[attribute].astype(str).to_numpy() == participant
    b_matches = candidate_b[attribute].astype(str).to_numpy() == participant
    directions = np.zeros(len(participant), dtype=np.int8)
    directions[a_matches & ~b_matches] = 1
    directions[b_matches & ~a_matches] = -1
    return directions


@dataclass(frozen=True)
class SingleAttributeMatchPredictor:
    """Choose a unique focal-attribute match, otherwise randomize."""

    attribute: str
    attribute_available: bool
    confidence_scale: float

    def directions(
        self,
        participant_profiles: pd.DataFrame,
        candidate_a: pd.DataFrame,
        candidate_b: pd.DataFrame,
    ) -> np.ndarray:
        return single_attribute_directions(
            participant_profiles,
            candidate_a,
            candidate_b,
            self.attribute,
        )

    def decision_function(
        self,
        participant_profiles: pd.DataFrame,
        candidate_a: pd.DataFrame,
        candidate_b: pd.DataFrame,
    ) -> np.ndarray:
        return (
            self.directions(
                participant_profiles,
                candidate_a,
                candidate_b,
            ).astype(float)
            * self.confidence_scale
        )


@dataclass(frozen=True)
class SingleAttributeMatchTrainer:
    """Fit probability confidence without changing the focal match rule."""

    attribute: str

    def fit(
        self,
        participant_profiles: pd.DataFrame,
        candidate_a: pd.DataFrame,
        candidate_b: pd.DataFrame,
        outcomes: Sequence[int] | np.ndarray,
    ) -> SingleAttributeMatchPredictor:
        directions = single_attribute_directions(
            participant_profiles,
            candidate_a,
            candidate_b,
            self.attribute,
        )
        scale = fit_confidence_scale(directions, outcomes)
        return SingleAttributeMatchPredictor(
            attribute=self.attribute,
            attribute_available=self.attribute in participant_profiles,
            confidence_scale=scale,
        )
