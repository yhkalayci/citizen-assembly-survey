"""PSD block metric with within-attribute skew-symmetric residuals.

For each attribute ``h``, the model decomposes respondent--candidate cost into

    C_h(p, c) = d_h(p, c)^2 + A_h(p, c),

where ``d_h`` is induced by a positive-semidefinite Mahalanobis block and
``A_h`` is skew-symmetric: ``A_h(u,v) = -A_h(v,u)`` and ``A_h(u,u)=0``.
The PSD component remains a genuine pseudometric.  The skew component captures
directional value effects that a symmetric distance cannot express.

There is one symmetric-metric and one skew parameter for every unordered pair
of attribute levels.  The complete model therefore has the same number of
parameters as the same-attribute conditional Bradley--Terry model.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import warnings

import cvxpy as cp
import numpy as np
import pandas as pd

from bradley_terry.block_diagonal_metric.model import (
    LOSS_FUNCTIONS,
    BlockDiagonalMetricDesign,
    _block_slices,
    _cvx_matrix_from_upper,
    _matrix_from_upper,
    _project_blocks_to_psd,
    build_block_diagonal_design,
)
from bradley_terry.large_margin_l1.model import _fit_probability_scale


SkewEntry = tuple[str, str, str]


@dataclass(frozen=True)
class DirectedMetricDesign:
    """Aligned PSD-distance and skew-residual comparison features."""

    metric: BlockDiagonalMetricDesign
    skew_entries: tuple[SkewEntry, ...]
    skew_cost_a: np.ndarray
    skew_cost_b: np.ndarray

    def __post_init__(self) -> None:
        first = np.asarray(self.skew_cost_a, dtype=float)
        second = np.asarray(self.skew_cost_b, dtype=float)
        if first.shape != second.shape or first.ndim != 2:
            raise ValueError("Skew feature matrices must be aligned")
        if first.shape != (self.metric.row_count, len(self.skew_entries)):
            raise ValueError("Skew features do not align with metric rows")
        if len(self.skew_entries) != self.metric.parameter_count:
            raise ValueError("Metric and skew blocks must have equal dimensions")
        object.__setattr__(self, "skew_cost_a", first)
        object.__setattr__(self, "skew_cost_b", second)

    @property
    def row_count(self) -> int:
        return self.metric.row_count

    @property
    def metric_difference(self) -> np.ndarray:
        return self.metric.difference

    @property
    def skew_difference(self) -> np.ndarray:
        return self.skew_cost_b - self.skew_cost_a

    @property
    def metric_parameter_count(self) -> int:
        return self.metric.parameter_count

    @property
    def skew_parameter_count(self) -> int:
        return len(self.skew_entries)

    @property
    def parameter_count(self) -> int:
        return self.metric_parameter_count + self.skew_parameter_count


def _skew_features(
    participant_values: np.ndarray,
    candidate_values: np.ndarray,
    categories: tuple[str, ...],
) -> tuple[np.ndarray, tuple[tuple[str, str], ...]]:
    columns: list[np.ndarray] = []
    entries: list[tuple[str, str]] = []
    for first_index, first in enumerate(categories):
        for second in categories[first_index + 1:]:
            columns.append(
                (
                    (
                        (participant_values == first)
                        & (candidate_values == second)
                    ).astype(float)
                    - (
                        (participant_values == second)
                        & (candidate_values == first)
                    ).astype(float)
                )
            )
            entries.append((first, second))
    return np.column_stack(columns), tuple(entries)


def build_directed_metric_design(
    participant: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attributes: Sequence[str],
    category_profiles: pd.DataFrame | None = None,
) -> DirectedMetricDesign:
    """Build PSD metric and skew residual features for all attributes."""
    names = tuple(attributes)
    metric = build_block_diagonal_design(
        participant,
        candidate_a,
        candidate_b,
        names,
        category_profiles=category_profiles,
    )
    skew_a_blocks: list[np.ndarray] = []
    skew_b_blocks: list[np.ndarray] = []
    entries: list[SkewEntry] = []
    for attribute, categories in zip(names, metric.categories):
        feature_a, pairs_a = _skew_features(
            participant[attribute].astype(str).to_numpy(),
            candidate_a[attribute].astype(str).to_numpy(),
            categories,
        )
        feature_b, pairs_b = _skew_features(
            participant[attribute].astype(str).to_numpy(),
            candidate_b[attribute].astype(str).to_numpy(),
            categories,
        )
        if pairs_a != pairs_b:
            raise RuntimeError("Candidate skew feature definitions differ")
        skew_a_blocks.append(feature_a)
        skew_b_blocks.append(feature_b)
        entries.extend(
            (attribute, first, second)
            for first, second in pairs_a
        )
    return DirectedMetricDesign(
        metric=metric,
        skew_entries=tuple(entries),
        skew_cost_a=np.concatenate(skew_a_blocks, axis=1),
        skew_cost_b=np.concatenate(skew_b_blocks, axis=1),
    )


@dataclass(frozen=True)
class DirectedMetricPredictor:
    """Fitted PSD metric core and skew-symmetric directional residual."""

    attributes: tuple[str, ...]
    categories: tuple[tuple[str, ...], ...]
    metric_feature_entries: tuple[tuple[str, str, str], ...]
    skew_entries: tuple[SkewEntry, ...]
    block_dimensions: tuple[int, ...]
    metric_weights: np.ndarray
    skew_weights: np.ndarray
    loss_function: str
    metric_regularization: float
    skew_regularization: float
    margin: float
    confidence_scale: float
    objective_value: float
    converged: bool
    iterations: int
    solver: str
    solver_status: str
    maximum_raw_psd_violation: float
    minimum_block_eigenvalue: float

    def __post_init__(self) -> None:
        metric = np.asarray(self.metric_weights, dtype=float)
        skew = np.asarray(self.skew_weights, dtype=float)
        if metric.shape != (len(self.metric_feature_entries),):
            raise ValueError("Metric matrix entries do not align")
        if skew.shape != (len(self.skew_entries),):
            raise ValueError("Skew entries do not align")
        if not np.isfinite(metric).all() or not np.isfinite(skew).all():
            raise ValueError("Directed metric contains non-finite weights")
        for block_slice, dimension in zip(
            _block_slices(self.block_dimensions),
            self.block_dimensions,
        ):
            eigenvalues = np.linalg.eigvalsh(
                _matrix_from_upper(metric[block_slice], dimension)
            )
            if float(eigenvalues.min()) < -1e-8:
                raise ValueError("A learned metric block is not PSD")
        object.__setattr__(self, "metric_weights", metric)
        object.__setattr__(self, "skew_weights", skew)

    @property
    def metric_parameter_count(self) -> int:
        return len(self.metric_weights)

    @property
    def skew_parameter_count(self) -> int:
        return len(self.skew_weights)

    @property
    def parameter_count(self) -> int:
        return self.metric_parameter_count + self.skew_parameter_count

    def decision_function(self, design: DirectedMetricDesign) -> np.ndarray:
        if (
            design.metric.attributes != self.attributes
            or design.metric.categories != self.categories
            or design.metric.feature_entries != self.metric_feature_entries
            or design.skew_entries != self.skew_entries
        ):
            raise ValueError("Prediction design does not match fitted model")
        with np.errstate(all="ignore"):
            scores = (
                design.metric_difference @ self.metric_weights
                + design.skew_difference @ self.skew_weights
            )
        if not np.isfinite(scores).all():
            raise FloatingPointError("Directed metric produced non-finite scores")
        return scores

    def probability_score(self, design: DirectedMetricDesign) -> np.ndarray:
        return self.decision_function(design) * self.confidence_scale

    def metric_block(self, attribute_index: int) -> np.ndarray:
        block_slice = _block_slices(self.block_dimensions)[attribute_index]
        return _matrix_from_upper(
            self.metric_weights[block_slice],
            self.block_dimensions[attribute_index],
        )

    def skew_matrix(self, attribute_index: int) -> np.ndarray:
        attribute = self.attributes[attribute_index]
        categories = self.categories[attribute_index]
        matrix = np.zeros((len(categories), len(categories)), dtype=float)
        lookup = {
            (first, second): weight
            for (entry_attribute, first, second), weight in zip(
                self.skew_entries,
                self.skew_weights,
            )
            if entry_attribute == attribute
        }
        for first_index, first in enumerate(categories):
            for second_index in range(first_index + 1, len(categories)):
                second = categories[second_index]
                weight = float(lookup[(first, second)])
                matrix[first_index, second_index] = weight
                matrix[second_index, first_index] = -weight
        return matrix


def fit_directed_metric(
    design: DirectedMetricDesign,
    outcomes: Sequence[int] | np.ndarray,
    training_mask: np.ndarray | None = None,
    metric_regularization: float = 0.001,
    skew_regularization: float = 0.001,
    margin: float = 1.0,
    loss_function: str = "squared_hinge",
    max_iter: int = 500,
    tolerance: float = 1e-7,
    solver: str = "CLARABEL",
) -> DirectedMetricPredictor:
    """Fit the convex PSD-plus-skew model."""
    if metric_regularization <= 0 or skew_regularization <= 0:
        raise ValueError("Regularization strengths must be positive")
    if loss_function not in LOSS_FUNCTIONS:
        raise ValueError(f"Unknown loss function: {loss_function}")
    if margin <= 0 or max_iter <= 0 or tolerance <= 0:
        raise ValueError("Optimization controls must be positive")
    y = np.asarray(outcomes, dtype=int)
    if y.shape != (design.row_count,) or not np.isin(y, [0, 1]).all():
        raise ValueError("Binary outcomes must align with the directed design")
    selected = (
        np.ones(len(y), dtype=bool)
        if training_mask is None
        else np.asarray(training_mask, dtype=bool)
    )
    if selected.shape != y.shape or not selected.any():
        raise ValueError("Training mask must select aligned comparisons")
    signed = 2 * y[selected] - 1

    metric_weights = cp.Variable(design.metric_parameter_count)
    skew_weights = cp.Variable(design.skew_parameter_count)
    matrices: list[cp.Expression] = []
    constraints: list[cp.Constraint] = []
    for block_slice, dimension in zip(
        design.metric.block_slices,
        design.metric.block_dimensions,
    ):
        matrix = _cvx_matrix_from_upper(metric_weights[block_slice], dimension)
        matrices.append(matrix)
        constraints.append(matrix >> 0)
    scores = (
        design.metric_difference[selected] @ metric_weights
        + design.skew_difference[selected] @ skew_weights
    )
    shortfalls = cp.pos(margin - cp.multiply(signed, scores))
    if loss_function == "hinge":
        empirical_loss = cp.sum(shortfalls) / int(selected.sum())
    else:
        empirical_loss = cp.sum_squares(shortfalls) / int(selected.sum())
    metric_penalty = 0.5 * metric_regularization * cp.sum(
        cp.hstack([cp.sum_squares(matrix) for matrix in matrices])
    )
    # A full skew matrix contains each free parameter twice, so this equals
    # alpha/2 times its squared Frobenius norm.
    skew_penalty = skew_regularization * cp.sum_squares(skew_weights)
    problem = cp.Problem(
        cp.Minimize(empirical_loss + metric_penalty + skew_penalty),
        constraints,
    )
    solver_name = solver.upper()
    if solver_name not in cp.installed_solvers():
        raise RuntimeError(f"Requested conic solver is not installed: {solver_name}")
    solver_options = {"max_iter": max_iter}
    if solver_name == "CLARABEL":
        solver_options.update({
            "tol_gap_abs": tolerance,
            "tol_gap_rel": tolerance,
            "tol_feas": tolerance,
        })
    try:
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message=r"Solution may be inaccurate.*",
                category=UserWarning,
                module=r"cvxpy\..*",
            )
            warnings.filterwarnings(
                "ignore",
                category=RuntimeWarning,
                module=r"cvxpy\..*",
            )
            problem.solve(solver=solver_name, verbose=False, **solver_options)
    except cp.error.SolverError as error:
        raise RuntimeError("Directed PSD-metric optimization failed") from error
    if (
        problem.status not in {cp.OPTIMAL, cp.OPTIMAL_INACCURATE}
        or metric_weights.value is None
        or skew_weights.value is None
        or not np.isfinite(metric_weights.value).all()
        or not np.isfinite(skew_weights.value).all()
    ):
        raise RuntimeError(f"Directed PSD optimization failed: {problem.status}")

    fitted_metric, raw_violation = _project_blocks_to_psd(
        np.asarray(metric_weights.value, dtype=float),
        design.metric.block_dimensions,
    )
    if raw_violation > max(1e-5, 10 * tolerance):
        raise RuntimeError("Directed solution violates a PSD block constraint")
    fitted_skew = np.asarray(skew_weights.value, dtype=float)
    minimum_eigenvalue = min(
        float(np.linalg.eigvalsh(
            _matrix_from_upper(fitted_metric[block_slice], dimension)
        ).min())
        for block_slice, dimension in zip(
            design.metric.block_slices,
            design.metric.block_dimensions,
        )
    )
    with np.errstate(all="ignore"):
        raw_scores = (
            design.metric_difference[selected] @ fitted_metric
            + design.skew_difference[selected] @ fitted_skew
        )
    shortfall_values = np.maximum(0.0, margin - signed * raw_scores)
    empirical_value = (
        float(shortfall_values.mean())
        if loss_function == "hinge"
        else float(np.square(shortfall_values).mean())
    )
    metric_frobenius = sum(
        float(np.sum(_matrix_from_upper(
            fitted_metric[block_slice],
            dimension,
        ) ** 2))
        for block_slice, dimension in zip(
            design.metric.block_slices,
            design.metric.block_dimensions,
        )
    )
    objective_value = float(
        empirical_value
        + 0.5 * metric_regularization * metric_frobenius
        + skew_regularization * np.dot(fitted_skew, fitted_skew)
    )
    confidence_scale = _fit_probability_scale(raw_scores, y[selected])
    if confidence_scale <= 0:
        raise RuntimeError("Calibration would alter directed metric choices")
    return DirectedMetricPredictor(
        attributes=design.metric.attributes,
        categories=design.metric.categories,
        metric_feature_entries=design.metric.feature_entries,
        skew_entries=design.skew_entries,
        block_dimensions=design.metric.block_dimensions,
        metric_weights=fitted_metric,
        skew_weights=fitted_skew,
        loss_function=loss_function,
        metric_regularization=metric_regularization,
        skew_regularization=skew_regularization,
        margin=margin,
        confidence_scale=confidence_scale,
        objective_value=objective_value,
        converged=problem.status == cp.OPTIMAL,
        iterations=int(problem.solver_stats.num_iters or 0),
        solver=solver_name,
        solver_status=str(problem.status),
        maximum_raw_psd_violation=raw_violation,
        minimum_block_eigenvalue=minimum_eigenvalue,
    )
