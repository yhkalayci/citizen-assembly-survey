"""Convex large-margin learner for a nonnegative weighted-L1 metric.

This implements the model specified in ``aaai_backup``. For each comparison,
the winner-oriented feature vector is

    z_i = Delta(p_i, c_i-) - Delta(p_i, c_i+),

and the fitted weights solve

    min_{w >= 0} mean_i max(0, margin - z_i' w)
                 + regularization_strength / 2 * ||w||_2^2.

This is the slack-variable quadratic program in the backup manuscript after
analytically eliminating the slack variables. The score used for prediction is
``D(p, c2) - D(p, c1)``; no sigmoid is part of the metric choice rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar

from ca_analysis.config import ORDERS


def _aligned_profiles(
    participant: pd.DataFrame,
    candidate_1: pd.DataFrame,
    candidate_2: pd.DataFrame,
    attributes: tuple[str, ...],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if not attributes:
        raise ValueError("At least one attribute is required")
    if not (len(participant) == len(candidate_1) == len(candidate_2)):
        raise ValueError("Participant and candidate profile rows must align")

    aligned: list[pd.DataFrame] = []
    for role, frame in (
        ("participant", participant),
        ("candidate 1", candidate_1),
        ("candidate 2", candidate_2),
    ):
        missing = [attribute for attribute in attributes if attribute not in frame]
        if missing:
            raise ValueError(f"{role} profile is missing attributes: {missing}")
        selected = frame.loc[:, list(attributes)].astype(str).reset_index(drop=True)
        if selected.eq("").any().any():
            raise ValueError(f"{role} profile contains empty values")
        aligned.append(selected)
    return aligned[0], aligned[1], aligned[2]


def attribute_distances(
    participant: pd.DataFrame,
    candidate: pd.DataFrame,
    attributes: Sequence[str],
) -> np.ndarray:
    """Return normalized ordinal or zero-one categorical distances."""
    names = tuple(attributes)
    if len(participant) != len(candidate):
        raise ValueError("Participant and candidate profile rows must align")
    columns: list[np.ndarray] = []
    for attribute in names:
        if attribute not in participant or attribute not in candidate:
            raise ValueError(f"Missing distance attribute: {attribute}")
        participant_values = participant[attribute].astype(str)
        candidate_values = candidate[attribute].astype(str)
        if attribute in ORDERS:
            order = {
                value: index
                for index, value in enumerate(ORDERS[attribute])
            }
            participant_index = participant_values.map(order).to_numpy(float)
            candidate_index = candidate_values.map(order).to_numpy(float)
            if (
                not np.isfinite(participant_index).all()
                or not np.isfinite(candidate_index).all()
            ):
                raise ValueError(f"Unknown ordinal category for {attribute}")
            columns.append(
                np.abs(participant_index - candidate_index)
                / max(len(order) - 1, 1)
            )
        else:
            columns.append(
                (
                    participant_values.to_numpy()
                    != candidate_values.to_numpy()
                ).astype(float)
            )
    result = np.column_stack(columns)
    if not np.isfinite(result).all():
        raise ValueError("Distance design contains non-finite values")
    return result


@dataclass(frozen=True)
class LargeMarginL1Design:
    """Candidate distances aligned to one comparison dataset."""

    attributes: tuple[str, ...]
    candidate_1_distances: np.ndarray
    candidate_2_distances: np.ndarray

    def __post_init__(self) -> None:
        first = np.asarray(self.candidate_1_distances, dtype=float)
        second = np.asarray(self.candidate_2_distances, dtype=float)
        if first.shape != second.shape or first.ndim != 2:
            raise ValueError("Candidate distance matrices must be aligned and 2-D")
        if first.shape[1] != len(self.attributes):
            raise ValueError("Distance columns must align with attributes")
        if not np.isfinite(first).all() or not np.isfinite(second).all():
            raise ValueError("Candidate distances must be finite")
        object.__setattr__(self, "candidate_1_distances", first)
        object.__setattr__(self, "candidate_2_distances", second)

    @property
    def difference(self) -> np.ndarray:
        """Return D(p,c2) features minus D(p,c1) features."""
        return self.candidate_2_distances - self.candidate_1_distances


def build_l1_design(
    participant: pd.DataFrame,
    candidate_1: pd.DataFrame,
    candidate_2: pd.DataFrame,
    attributes: Sequence[str],
) -> LargeMarginL1Design:
    """Build the order-aware attribute-distance representation."""
    names = tuple(attributes)
    p, c1, c2 = _aligned_profiles(
        participant,
        candidate_1,
        candidate_2,
        names,
    )
    return LargeMarginL1Design(
        attributes=names,
        candidate_1_distances=attribute_distances(p, c1, names),
        candidate_2_distances=attribute_distances(p, c2, names),
    )


def _fit_probability_scale(
    raw_scores: np.ndarray,
    outcomes: np.ndarray,
) -> float:
    """Fit a probability-only scale without changing metric choices."""
    scores = np.asarray(raw_scores, dtype=float)
    y = np.asarray(outcomes, dtype=int)
    if scores.shape != y.shape or not np.isin(y, [0, 1]).all():
        raise ValueError("Scores and binary outcomes must align")
    if not np.any(np.abs(scores) > 1e-15):
        return 0.0
    signed = 2 * y - 1
    result = minimize_scalar(
        lambda scale: float(
            np.logaddexp(0.0, -signed * scores * scale).mean()
        ),
        bounds=(0.0, 20.0),
        method="bounded",
        options={"xatol": 1e-10},
    )
    if not result.success or not np.isfinite(result.x):
        raise RuntimeError("Large-margin probability calibration failed")
    return float(result.x)


def _hinge_objective_and_gradient(
    weights: np.ndarray,
    winner_differences: np.ndarray,
    regularization_strength: float,
    margin: float,
) -> tuple[float, np.ndarray]:
    """Evaluate the reduced slack-variable QP and one valid subgradient."""
    values = np.asarray(weights, dtype=float)
    with np.errstate(all="ignore"):
        shortfalls = margin - winner_differences @ values
    if not np.isfinite(shortfalls).all():
        return float("inf"), np.zeros_like(values)
    active = shortfalls > 0.0
    loss = float(
        np.maximum(shortfalls, 0.0).mean()
        + 0.5 * regularization_strength * np.dot(values, values)
    )
    gradient = regularization_strength * values
    if active.any():
        gradient = gradient - winner_differences[active].sum(axis=0) / len(
            winner_differences
        )
    return loss, gradient


@dataclass(frozen=True)
class LargeMarginL1Predictor:
    """A fitted nonnegative weighted-L1 metric."""

    attributes: tuple[str, ...]
    weights: np.ndarray
    regularization_strength: float
    margin: float
    confidence_scale: float
    objective_value: float
    converged: bool
    iterations: int

    def __post_init__(self) -> None:
        values = np.asarray(self.weights, dtype=float)
        if values.shape != (len(self.attributes),):
            raise ValueError("One metric weight is required per attribute")
        if not np.isfinite(values).all() or np.any(values < -1e-10):
            raise ValueError("Metric weights must be finite and nonnegative")
        object.__setattr__(self, "weights", np.maximum(values, 0.0))

    def decision_function(self, design: LargeMarginL1Design) -> np.ndarray:
        """Return metric distance to candidate 2 minus candidate 1."""
        if design.attributes != self.attributes:
            raise ValueError("Prediction design attributes do not match the model")
        with np.errstate(all="ignore"):
            scores = design.difference @ self.weights
        if not np.isfinite(scores).all():
            raise FloatingPointError("Metric prediction produced non-finite scores")
        return scores

    def probability_score(self, design: LargeMarginL1Design) -> np.ndarray:
        """Return a calibrated score used only for probability diagnostics."""
        return self.decision_function(design) * self.confidence_scale


def fit_large_margin_l1(
    design: LargeMarginL1Design,
    outcomes: Sequence[int] | np.ndarray,
    training_mask: np.ndarray | None = None,
    regularization_strength: float = 0.01,
    margin: float = 1.0,
    max_iter: int = 3000,
    tolerance: float = 1e-12,
) -> LargeMarginL1Predictor:
    """Fit the backup manuscript's nonnegative hinge-loss metric."""
    if regularization_strength <= 0:
        raise ValueError("regularization_strength must be positive")
    if margin < 0:
        raise ValueError("margin must be nonnegative")
    if max_iter <= 0 or tolerance <= 0:
        raise ValueError("Optimization controls must be positive")

    y = np.asarray(outcomes, dtype=int)
    if y.shape != (len(design.difference),) or not np.isin(y, [0, 1]).all():
        raise ValueError("Binary outcomes must align with the design")
    selected = (
        np.ones(len(y), dtype=bool)
        if training_mask is None
        else np.asarray(training_mask, dtype=bool)
    )
    if selected.shape != y.shape or not selected.any():
        raise ValueError("Training mask must select aligned comparisons")

    signed = 2 * y[selected] - 1
    winner_differences = signed[:, None] * design.difference[selected]
    objective = lambda weights: _hinge_objective_and_gradient(
        weights,
        winner_differences,
        regularization_strength,
        margin,
    )
    bounds = [(0.0, None)] * len(design.attributes)
    candidates = []
    for initial in (
        np.zeros(len(design.attributes), dtype=float),
        np.ones(len(design.attributes), dtype=float),
    ):
        result = minimize(
            objective,
            initial,
            method="SLSQP",
            jac=True,
            bounds=bounds,
            options={"maxiter": max_iter, "ftol": tolerance},
        )
        if result.success and np.isfinite(result.fun):
            candidates.append(result)
    if not candidates:
        raise RuntimeError("Large-margin weighted-L1 optimization failed")
    fitted = min(candidates, key=lambda result: float(result.fun))
    weights = np.maximum(np.asarray(fitted.x, dtype=float), 0.0)
    with np.errstate(all="ignore"):
        raw_scores = design.difference[selected] @ weights
    if not np.isfinite(raw_scores).all():
        raise FloatingPointError("Large-margin fit produced non-finite scores")
    confidence_scale = _fit_probability_scale(raw_scores, y[selected])
    if confidence_scale <= 0:
        raise RuntimeError(
            "Probability scale is nonpositive; it would alter hard predictions"
        )
    return LargeMarginL1Predictor(
        attributes=design.attributes,
        weights=weights,
        regularization_strength=regularization_strength,
        margin=margin,
        confidence_scale=confidence_scale,
        objective_value=float(fitted.fun),
        converged=bool(fitted.success),
        iterations=int(fitted.nit),
    )
