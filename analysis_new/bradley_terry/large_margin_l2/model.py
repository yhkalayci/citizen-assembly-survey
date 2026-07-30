"""Convex large-margin learner for a nonnegative weighted-L2 metric.

For per-attribute distances ``delta_h``, the weighted-L2 metric is

    D_2(p, c) = sqrt(sum_h w_h * delta_h(p_h, c_h)**2).

Candidate ordering is unchanged if the square root is omitted. Following the
backup manuscript's convex ranking formulation, this module therefore learns
from and predicts with the weighted squared distance

    D_2(p, c)**2 = sum_h w_h * delta_h(p_h, c_h)**2.

Categorical distances are zero or one, so this transformation changes only
ordinal attributes: age group, education level, and climate concern.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
import pandas as pd

from bradley_terry.large_margin_l1.model import (
    LargeMarginL1Design,
    LargeMarginL1Predictor,
    build_l1_design,
    fit_large_margin_l1,
)


@dataclass(frozen=True)
class LargeMarginL2Design(LargeMarginL1Design):
    """Squared per-attribute distances aligned to one comparison dataset."""


@dataclass(frozen=True)
class LargeMarginL2Predictor(LargeMarginL1Predictor):
    """A fitted nonnegative weighted-L2 metric."""


def build_l2_design(
    participant: pd.DataFrame,
    candidate_1: pd.DataFrame,
    candidate_2: pd.DataFrame,
    attributes: Sequence[str],
) -> LargeMarginL2Design:
    """Build powered L2 features from the audited order-aware distances."""
    l1_design = build_l1_design(
        participant,
        candidate_1,
        candidate_2,
        attributes,
    )
    return LargeMarginL2Design(
        attributes=l1_design.attributes,
        candidate_1_distances=np.square(l1_design.candidate_1_distances),
        candidate_2_distances=np.square(l1_design.candidate_2_distances),
    )


def fit_large_margin_l2(
    design: LargeMarginL2Design,
    outcomes: Sequence[int] | np.ndarray,
    training_mask: np.ndarray | None = None,
    regularization_strength: float = 0.01,
    margin: float = 1.0,
    max_iter: int = 3000,
    tolerance: float = 1e-12,
) -> LargeMarginL2Predictor:
    """Fit nonnegative L2 weights with the audited convex hinge objective."""
    fitted = fit_large_margin_l1(
        design,
        outcomes,
        training_mask=training_mask,
        regularization_strength=regularization_strength,
        margin=margin,
        max_iter=max_iter,
        tolerance=tolerance,
    )
    return LargeMarginL2Predictor(
        attributes=fitted.attributes,
        weights=fitted.weights,
        regularization_strength=fitted.regularization_strength,
        margin=fitted.margin,
        confidence_scale=fitted.confidence_scale,
        objective_value=fitted.objective_value,
        converged=fitted.converged,
        iterations=fitted.iterations,
    )
