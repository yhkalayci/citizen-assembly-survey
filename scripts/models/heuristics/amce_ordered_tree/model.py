"""AMCE-ordered participant-to-candidate matching decision tree."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar


def _profile_frame(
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


def estimate_amce_order(
    participant_profiles: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    outcomes: Sequence[int] | np.ndarray,
    respondent_ids: Sequence[str] | np.ndarray,
    attributes: tuple[str, ...],
) -> pd.DataFrame:
    """Estimate training-only mismatch AMCEs and rank absolute magnitudes."""
    participant = _profile_frame(
        participant_profiles,
        attributes,
        "participant",
    )
    alternative_a = _profile_frame(candidate_a, attributes, "candidate a")
    alternative_b = _profile_frame(candidate_b, attributes, "candidate b")
    y = np.asarray(outcomes, dtype=int)
    ids = np.asarray(respondent_ids, dtype=str)
    row_count = len(participant)
    if not (
        len(alternative_a)
        == len(alternative_b)
        == len(y)
        == len(ids)
        == row_count
    ):
        raise ValueError("All AMCE training inputs must contain the same rows")
    if row_count == 0 or not np.isin(y, [0, 1]).all():
        raise ValueError("AMCE outcomes must be nonempty and binary")

    rows: list[dict] = []
    candidate_ids = np.concatenate([ids, ids])
    candidate_chosen = np.concatenate([y, 1 - y]).astype(float)
    for attribute_index, attribute in enumerate(attributes):
        respondent = participant[attribute].astype(str).to_numpy()
        mismatch = np.concatenate(
            [
                respondent
                != alternative_a[attribute].astype(str).to_numpy(),
                respondent
                != alternative_b[attribute].astype(str).to_numpy(),
            ]
        ).astype(int)
        candidate_rows = pd.DataFrame(
            {
                "respondent_id": candidate_ids,
                "mismatch": mismatch,
                "chosen": candidate_chosen,
            }
        )
        respondent_rates = candidate_rows.groupby(
            ["respondent_id", "mismatch"]
        )["chosen"].mean().unstack("mismatch")
        if 0 not in respondent_rates or 1 not in respondent_rates:
            effects = pd.Series(dtype=float)
        else:
            complete = respondent_rates.dropna(subset=[0, 1])
            effects = complete[1] - complete[0]
        estimate = float(effects.mean()) if len(effects) else 0.0
        rows.append(
            {
                "attribute": attribute,
                "estimate": estimate,
                "magnitude": abs(estimate),
                "respondents_with_both_states": int(len(effects)),
                "attribute_index": attribute_index,
            }
        )
    result = pd.DataFrame(rows).sort_values(
        ["magnitude", "attribute_index"],
        ascending=[False, True],
        kind="stable",
    )
    result.insert(0, "rank", np.arange(1, len(result) + 1))
    return result.reset_index(drop=True)


def ordered_match_directions(
    participant_profiles: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    ordered_attributes: Sequence[str],
) -> tuple[np.ndarray, np.ndarray]:
    """Apply the first-unique-participant-match rule.

    Returns directions (+1 for candidate A, -1 for B, 0 unresolved) and the
    one-indexed tree rank at which each comparison was resolved (0 unresolved).
    """
    attributes = tuple(ordered_attributes)
    if not attributes:
        raise ValueError("At least one ordered attribute is required")
    participant = _profile_frame(
        participant_profiles,
        attributes,
        "participant",
    )
    alternative_a = _profile_frame(candidate_a, attributes, "candidate a")
    alternative_b = _profile_frame(candidate_b, attributes, "candidate b")
    if not (
        len(participant) == len(alternative_a) == len(alternative_b)
    ):
        raise ValueError("All prediction profiles must contain the same rows")

    directions = np.zeros(len(participant), dtype=np.int8)
    decision_ranks = np.zeros(len(participant), dtype=np.int16)
    unresolved = np.ones(len(participant), dtype=bool)
    for rank, attribute in enumerate(attributes, start=1):
        respondent = participant[attribute].astype(str).to_numpy()
        a_matches = (
            alternative_a[attribute].astype(str).to_numpy() == respondent
        )
        b_matches = (
            alternative_b[attribute].astype(str).to_numpy() == respondent
        )
        decisive = unresolved & np.logical_xor(a_matches, b_matches)
        directions[decisive & a_matches] = 1
        directions[decisive & b_matches] = -1
        decision_ranks[decisive] = rank
        unresolved[decisive] = False
    return directions, decision_ranks


def fit_confidence_scale(
    directions: np.ndarray,
    outcomes: Sequence[int] | np.ndarray,
) -> float:
    """Fit a nonnegative scalar for finite probability metrics.

    The scalar does not change hard choices or accuracy; it only calibrates the
    deterministic tree direction for log-loss, Brier, and calibration reports.
    """
    direction = np.asarray(directions, dtype=float)
    y = np.asarray(outcomes, dtype=int)
    if direction.shape != y.shape or not np.isin(direction, [-1, 0, 1]).all():
        raise ValueError("Directions and outcomes must be aligned")
    if not np.isin(y, [0, 1]).all():
        raise ValueError("Outcomes must be binary")
    if not np.any(direction):
        return 0.0
    signed = 2 * y - 1
    result = minimize_scalar(
        lambda scale: float(
            np.logaddexp(0.0, -signed * direction * scale).mean()
        ),
        bounds=(0.0, 20.0),
        method="bounded",
        options={"xatol": 1e-10},
    )
    if not result.success or not np.isfinite(result.x):
        raise RuntimeError("Tree confidence calibration failed")
    return float(result.x)


@dataclass(frozen=True)
class AmceMatchingTreePredictor:
    """Fitted AMCE order plus a probability-calibration scale."""

    attributes: tuple[str, ...]
    attribute_order: tuple[str, ...]
    amce_table: pd.DataFrame
    confidence_scale: float

    def directions(
        self,
        participant_profiles: pd.DataFrame,
        candidate_a: pd.DataFrame,
        candidate_b: pd.DataFrame,
    ) -> tuple[np.ndarray, np.ndarray]:
        return ordered_match_directions(
            participant_profiles,
            candidate_a,
            candidate_b,
            self.attribute_order,
        )

    def decision_function(
        self,
        participant_profiles: pd.DataFrame,
        candidate_a: pd.DataFrame,
        candidate_b: pd.DataFrame,
    ) -> np.ndarray:
        directions, _ = self.directions(
            participant_profiles,
            candidate_a,
            candidate_b,
        )
        return directions.astype(float) * self.confidence_scale


@dataclass(frozen=True)
class AmceMatchingTreeTrainer:
    """Fit the AMCE ordering and confidence scale on training participants."""

    attributes: tuple[str, ...]

    def fit(
        self,
        participant_profiles: pd.DataFrame,
        candidate_a: pd.DataFrame,
        candidate_b: pd.DataFrame,
        outcomes: Sequence[int] | np.ndarray,
        respondent_ids: Sequence[str] | np.ndarray,
    ) -> AmceMatchingTreePredictor:
        amce_table = estimate_amce_order(
            participant_profiles,
            candidate_a,
            candidate_b,
            outcomes,
            respondent_ids,
            self.attributes,
        )
        attribute_order = tuple(amce_table["attribute"].astype(str))
        directions, _ = ordered_match_directions(
            participant_profiles,
            candidate_a,
            candidate_b,
            attribute_order,
        )
        confidence_scale = fit_confidence_scale(directions, outcomes)
        return AmceMatchingTreePredictor(
            attributes=self.attributes,
            attribute_order=attribute_order,
            amce_table=amce_table,
            confidence_scale=confidence_scale,
        )
