"""Richer categorical metric representations with cross-attribute terms.

Every model first builds a candidate cost vector ``phi(p, c)`` and then learns

    D(p, c) = w' phi(p, c).

The pairwise score is ``D(p, b) - D(p, a)``, so swapping alternatives always
negates the score. Two representations are supported:

``quadratic_profile``
    A full symmetric quadratic form in the one-hot profile difference. This
    exposes all category-level cross-attribute products.

``category_cross``
    Attribute distances, category-specific symmetric mismatches, all
    attribute-distance products, and category-mismatch by other-attribute
    distance interactions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import warnings

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import OneHotEncoder

from ca_analysis.config import ORDERS
from ca_analysis.structural import _logistic_loss_and_gradient


def _aligned_profiles(
    participant: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attributes: tuple[str, ...],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if not (len(participant) == len(candidate_a) == len(candidate_b)):
        raise ValueError("Profile rows must align")
    result: list[pd.DataFrame] = []
    for role, frame in (
        ("participant", participant),
        ("candidate a", candidate_a),
        ("candidate b", candidate_b),
    ):
        missing = [attribute for attribute in attributes if attribute not in frame]
        if missing:
            raise ValueError(f"{role} profile is missing columns: {missing}")
        selected = frame.loc[:, attributes].astype(str).reset_index(drop=True)
        if (selected == "").any().any():
            raise ValueError(f"{role} profile contains empty values")
        result.append(selected)
    return result[0], result[1], result[2]


def _attribute_distances(
    participant: pd.DataFrame,
    candidate: pd.DataFrame,
    attributes: tuple[str, ...],
) -> np.ndarray:
    columns: list[np.ndarray] = []
    for attribute in attributes:
        p = participant[attribute].astype(str)
        c = candidate[attribute].astype(str)
        if attribute in ORDERS:
            order = {value: index for index, value in enumerate(ORDERS[attribute])}
            p_index = p.map(order).to_numpy(float)
            c_index = c.map(order).to_numpy(float)
            columns.append(
                np.abs(p_index - c_index) / max(len(order) - 1, 1)
            )
        else:
            columns.append((p.to_numpy() != c.to_numpy()).astype(float))
    return np.column_stack(columns)


@dataclass(frozen=True)
class MetricDesign:
    """Aligned candidate cost vectors for one scenario."""

    mode: str
    attributes: tuple[str, ...]
    feature_names: tuple[str, ...]
    cost_a: np.ndarray
    cost_b: np.ndarray

    def __post_init__(self) -> None:
        a = np.asarray(self.cost_a, dtype=float)
        b = np.asarray(self.cost_b, dtype=float)
        if a.shape != b.shape or a.ndim != 2:
            raise ValueError("Candidate cost matrices must be aligned 2-D arrays")
        if a.shape[1] != len(self.feature_names):
            raise ValueError("Feature names must align with candidate costs")
        if not np.isfinite(a).all() or not np.isfinite(b).all():
            raise ValueError("Metric design contains non-finite values")
        object.__setattr__(self, "cost_a", a)
        object.__setattr__(self, "cost_b", b)

    @property
    def difference(self) -> np.ndarray:
        """Return features whose dot product scores candidate a over b."""
        return self.cost_b - self.cost_a


def build_quadratic_profile_design(
    participant: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attributes: Sequence[str],
    category_profiles: pd.DataFrame | None = None,
) -> MetricDesign:
    """Build a full category-level quadratic profile-difference design."""
    names = tuple(attributes)
    p, a, b = _aligned_profiles(participant, candidate_a, candidate_b, names)
    categories = (
        pd.concat([p, a, b], ignore_index=True)
        if category_profiles is None
        else category_profiles.loc[:, names].astype(str)
    )
    encoder = OneHotEncoder(
        handle_unknown="ignore",
        sparse_output=False,
        dtype=float,
    )
    encoder.fit(categories)
    p_encoded = encoder.transform(p)
    a_encoded = encoder.transform(a)
    b_encoded = encoder.transform(b)
    encoded_names = tuple(encoder.get_feature_names_out(names))
    upper = np.triu_indices(len(encoded_names))
    multipliers = np.where(upper[0] == upper[1], 1.0, 2.0)

    def costs(candidate: np.ndarray) -> np.ndarray:
        difference = p_encoded - candidate
        return (
            difference[:, upper[0]]
            * difference[:, upper[1]]
            * multipliers
        )

    feature_names = tuple(
        f"quadratic::{encoded_names[i]}*{encoded_names[j]}"
        for i, j in zip(*upper)
    )
    return MetricDesign(
        mode="quadratic_profile",
        attributes=names,
        feature_names=feature_names,
        cost_a=costs(a_encoded),
        cost_b=costs(b_encoded),
    )


def _build_category_design(
    participant: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attributes: Sequence[str],
    category_profiles: pd.DataFrame | None = None,
    coarse_interaction_degree: int = 2,
    include_conditional_cross: bool = True,
    mode: str = "category_cross",
) -> MetricDesign:
    """Build granular symmetric mismatch costs, optionally with interactions."""
    names = tuple(attributes)
    p, a, b = _aligned_profiles(participant, candidate_a, candidate_b, names)
    categories_frame = (
        pd.concat([p, a, b], ignore_index=True)
        if category_profiles is None
        else category_profiles.loc[:, names].astype(str)
    )
    categories = {
        attribute: tuple(sorted(categories_frame[attribute].unique()))
        for attribute in names
    }
    distance_a = _attribute_distances(p, a, names)
    distance_b = _attribute_distances(p, b, names)

    category_names: list[str] = []
    category_attributes: list[int] = []
    category_a: list[np.ndarray] = []
    category_b: list[np.ndarray] = []
    for attribute_index, attribute in enumerate(names):
        p_values = p[attribute].to_numpy()
        a_values = a[attribute].to_numpy()
        b_values = b[attribute].to_numpy()
        values = categories[attribute]
        for first_index, first in enumerate(values):
            for second in values[first_index + 1 :]:
                category_names.append(
                    f"mismatch::{attribute}::{first}<->{second}"
                )
                category_attributes.append(attribute_index)
                category_a.append(
                    (
                        ((p_values == first) & (a_values == second))
                        | ((p_values == second) & (a_values == first))
                    ).astype(float)
                )
                category_b.append(
                    (
                        ((p_values == first) & (b_values == second))
                        | ((p_values == second) & (b_values == first))
                    ).astype(float)
                )
    category_cost_a = np.column_stack(category_a)
    category_cost_b = np.column_stack(category_b)

    blocks_a: list[np.ndarray] = [distance_a, category_cost_a]
    blocks_b: list[np.ndarray] = [distance_b, category_cost_b]
    feature_names: list[str] = [
        f"distance::{attribute}" for attribute in names
    ] + category_names

    if coarse_interaction_degree >= 2:
        # Coarse distance-by-distance interactions.
        for first in range(len(names)):
            for second in range(first + 1, len(names)):
                blocks_a.append(
                    (distance_a[:, first] * distance_a[:, second])[:, None]
                )
                blocks_b.append(
                    (distance_b[:, first] * distance_b[:, second])[:, None]
                )
                feature_names.append(
                    f"cross::{names[first]}*{names[second]}"
                )

    if coarse_interaction_degree >= 3:
        for first in range(len(names)):
            for second in range(first + 1, len(names)):
                for third in range(second + 1, len(names)):
                    blocks_a.append(
                        (
                            distance_a[:, first]
                            * distance_a[:, second]
                            * distance_a[:, third]
                        )[:, None]
                    )
                    blocks_b.append(
                        (
                            distance_b[:, first]
                            * distance_b[:, second]
                            * distance_b[:, third]
                        )[:, None]
                    )
                    feature_names.append(
                        f"triple::{names[first]}*{names[second]}"
                        f"*{names[third]}"
                    )

    if include_conditional_cross:
        # Let each category-specific mismatch depend on every other
        # attribute's distance.
        for category_index, source_attribute in enumerate(category_attributes):
            for other_attribute in range(len(names)):
                if other_attribute == source_attribute:
                    continue
                blocks_a.append(
                    (
                        category_cost_a[:, category_index]
                        * distance_a[:, other_attribute]
                    )[:, None]
                )
                blocks_b.append(
                    (
                        category_cost_b[:, category_index]
                        * distance_b[:, other_attribute]
                    )[:, None]
                )
                feature_names.append(
                    f"conditional::{category_names[category_index]}"
                    f"*distance::{names[other_attribute]}"
                )

    return MetricDesign(
        mode=mode,
        attributes=names,
        feature_names=tuple(feature_names),
        cost_a=np.column_stack(blocks_a),
        cost_b=np.column_stack(blocks_b),
    )


def build_category_metric_design(
    participant: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attributes: Sequence[str],
    category_profiles: pd.DataFrame | None = None,
) -> MetricDesign:
    """Build additive category-specific symmetric mismatch costs."""
    return _build_category_design(
        participant,
        candidate_a,
        candidate_b,
        attributes,
        category_profiles,
        coarse_interaction_degree=1,
        include_conditional_cross=False,
        mode="category_metric",
    )


def build_compact_category_cross_design(
    participant: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attributes: Sequence[str],
    category_profiles: pd.DataFrame | None = None,
) -> MetricDesign:
    """Build category costs plus compact pairwise attribute interactions."""
    return _build_category_design(
        participant,
        candidate_a,
        candidate_b,
        attributes,
        category_profiles,
        coarse_interaction_degree=2,
        include_conditional_cross=False,
        mode="compact_category_cross",
    )


def build_cubic_category_cross_design(
    participant: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attributes: Sequence[str],
    category_profiles: pd.DataFrame | None = None,
) -> MetricDesign:
    """Build category costs with pairwise and three-way attribute interactions."""
    return _build_category_design(
        participant,
        candidate_a,
        candidate_b,
        attributes,
        category_profiles,
        coarse_interaction_degree=3,
        include_conditional_cross=False,
        mode="cubic_category_cross",
    )


def build_category_cross_design(
    participant: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attributes: Sequence[str],
    category_profiles: pd.DataFrame | None = None,
) -> MetricDesign:
    """Build category-specific costs with cross-attribute interactions."""
    return _build_category_design(
        participant,
        candidate_a,
        candidate_b,
        attributes,
        category_profiles,
        coarse_interaction_degree=2,
        include_conditional_cross=True,
        mode="category_cross",
    )


@dataclass(frozen=True)
class MetricPredictor:
    """A fitted linear cost function over a rich metric design."""

    mode: str
    feature_names: tuple[str, ...]
    coefficients: np.ndarray
    regularization_strength: float
    nonnegative: bool
    l1_ratio: float
    converged: bool
    iterations: int

    def decision_function(self, design: MetricDesign) -> np.ndarray:
        if design.mode != self.mode:
            raise ValueError("Metric design mode differs from fitted mode")
        if design.feature_names != self.feature_names:
            raise ValueError("Metric design columns differ from fitted columns")
        with np.errstate(all="ignore"):
            scores = design.difference @ self.coefficients
        if not np.isfinite(scores).all():
            raise FloatingPointError("Metric prediction produced non-finite scores")
        return scores

    @property
    def parameter_count(self) -> int:
        return int(len(self.coefficients))


def fit_metric(
    design: MetricDesign,
    outcomes: Sequence[int] | np.ndarray,
    train_mask: np.ndarray,
    regularization_strength: float,
    nonnegative: bool = False,
    l1_ratio: float = 0.0,
    max_iter: int = 600,
) -> MetricPredictor:
    """Fit a regularized pairwise metric on selected rows."""
    y = np.asarray(outcomes, dtype=int)
    mask = np.asarray(train_mask, dtype=bool)
    if y.shape != (len(design.cost_a),) or mask.shape != y.shape:
        raise ValueError("Outcomes and mask must align with metric rows")
    if not mask.any():
        raise ValueError("Training mask is empty")
    if not np.isin(y, [0, 1]).all():
        raise ValueError("Outcomes must be binary")
    if regularization_strength <= 0:
        raise ValueError("regularization_strength must be positive")
    if not 0.0 <= l1_ratio <= 1.0:
        raise ValueError("l1_ratio must lie between zero and one")
    if nonnegative and l1_ratio:
        raise ValueError("Sparse and nonnegative constraints cannot be combined")
    x = design.difference[mask]
    signed_y = 2.0 * y[mask] - 1.0

    if nonnegative:
        result = minimize(
            lambda value: _logistic_loss_and_gradient(
                value,
                x,
                signed_y,
                regularization_strength,
            ),
            np.zeros(x.shape[1]),
            method="L-BFGS-B",
            jac=True,
            bounds=[(0.0, None)] * x.shape[1],
            options={"maxiter": max_iter, "ftol": 1e-9},
        )
        coefficients = result.x
        converged = bool(result.success)
        iterations = int(result.nit)
    else:
        # sklearn minimizes sum(loss) + ||w||^2/(2C), whereas the project
        # objective uses mean(loss) + lambda*||w||^2/2.
        c_value = 1.0 / (len(x) * regularization_strength)
        penalty = "l1" if l1_ratio == 1.0 else (
            "elasticnet" if l1_ratio > 0.0 else "l2"
        )
        solver = "liblinear" if penalty == "l1" else (
            "saga" if penalty == "elasticnet" else "lbfgs"
        )
        model = LogisticRegression(
            penalty=penalty,
            C=c_value,
            fit_intercept=False,
            solver=solver,
            l1_ratio=l1_ratio if penalty == "elasticnet" else None,
            max_iter=max_iter,
            tol=1e-8,
            random_state=20260719,
        )
        with warnings.catch_warnings(), np.errstate(all="ignore"):
            warnings.filterwarnings(
                "ignore",
                category=RuntimeWarning,
                module=r"sklearn\..*",
            )
            model.fit(x, y[mask])
        coefficients = model.coef_[0]
        converged = bool(model.n_iter_[0] < max_iter)
        iterations = int(model.n_iter_[0])

    if not np.isfinite(coefficients).all():
        raise FloatingPointError("Metric fit produced non-finite coefficients")
    return MetricPredictor(
        mode=design.mode,
        feature_names=design.feature_names,
        coefficients=np.asarray(coefficients, dtype=float),
        regularization_strength=regularization_strength,
        nonnegative=nonnegative,
        l1_ratio=l1_ratio,
        converged=converged,
        iterations=iterations,
    )
