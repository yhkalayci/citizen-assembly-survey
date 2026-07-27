"""Convex hinge-loss learning of a block-diagonal Mahalanobis metric.

Each categorical attribute is reference-coded separately.  For attribute
``h``, the model learns a positive-semidefinite matrix ``M_h`` and defines

    d_h(p_h, c_h)^2 = (x(p_h) - x(c_h))^T M_h (x(p_h) - x(c_h)).

The complete matrix is block diagonal, so cross-attribute entries are fixed to
zero.  A pairwise choice score is the difference between candidate 2's and
candidate 1's total squared distances from the respondent.  The matrices solve
the convex semidefinite problem

    min_M mean_i max(0, margin - y_i score_i)
          + alpha/2 sum_h ||M_h||_F^2
    subject to M_h being PSD for every h.

Using squared distances keeps the hinge problem linear in the matrix entries.
It does not change which of two candidates is closer under the corresponding
Mahalanobis distance.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import warnings

import cvxpy as cp
import numpy as np
import pandas as pd

from bradley_terry.large_margin_l1.model import _fit_probability_scale


MatrixEntry = tuple[str, str, str]
LOSS_FUNCTIONS = ("hinge", "squared_hinge")


def _aligned_profiles(
    participant: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attributes: tuple[str, ...],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if not attributes:
        raise ValueError("At least one attribute is required")
    if not (len(participant) == len(candidate_a) == len(candidate_b)):
        raise ValueError("Participant and candidate profile rows must align")
    aligned: list[pd.DataFrame] = []
    for role, frame in (
        ("participant", participant),
        ("candidate a", candidate_a),
        ("candidate b", candidate_b),
    ):
        missing = [attribute for attribute in attributes if attribute not in frame]
        if missing:
            raise ValueError(f"{role} profile is missing attributes: {missing}")
        selected = frame.loc[:, list(attributes)].astype(str).reset_index(drop=True)
        if selected.eq("").any().any():
            raise ValueError(f"{role} profile contains empty values")
        aligned.append(selected)
    return aligned[0], aligned[1], aligned[2]


def _reference_encode(values: np.ndarray, categories: tuple[str, ...]) -> np.ndarray:
    """Encode the first category as zero and all others as unit vectors."""
    result = np.zeros((len(values), len(categories) - 1), dtype=float)
    lookup = {category: index for index, category in enumerate(categories[1:])}
    for row, value in enumerate(values):
        if value not in categories:
            raise ValueError(f"Unknown category in metric design: {value}")
        if value != categories[0]:
            result[row, lookup[value]] = 1.0
    return result


def _quadratic_features(difference: np.ndarray) -> np.ndarray:
    """Return unique symmetric-matrix features for ``z^T M z``."""
    columns: list[np.ndarray] = []
    dimension = difference.shape[1]
    for row in range(dimension):
        for column in range(row, dimension):
            multiplier = 1.0 if row == column else 2.0
            columns.append(
                multiplier * difference[:, row] * difference[:, column]
            )
    return np.column_stack(columns)


def _block_slices(block_dimensions: tuple[int, ...]) -> tuple[slice, ...]:
    slices: list[slice] = []
    start = 0
    for dimension in block_dimensions:
        width = dimension * (dimension + 1) // 2
        slices.append(slice(start, start + width))
        start += width
    return tuple(slices)


def _matrix_from_upper(
    values: np.ndarray,
    dimension: int,
) -> np.ndarray:
    matrix = np.zeros((dimension, dimension), dtype=float)
    index = 0
    for row in range(dimension):
        for column in range(row, dimension):
            matrix[row, column] = values[index]
            matrix[column, row] = values[index]
            index += 1
    return matrix


def _cvx_matrix_from_upper(
    values: cp.Expression,
    dimension: int,
) -> cp.Expression:
    index: dict[tuple[int, int], int] = {}
    cursor = 0
    for row in range(dimension):
        for column in range(row, dimension):
            index[(row, column)] = cursor
            cursor += 1
    return cp.bmat([
        [
            values[index[(min(row, column), max(row, column))]]
            for column in range(dimension)
        ]
        for row in range(dimension)
    ])


def _upper_from_matrix(matrix: np.ndarray) -> np.ndarray:
    return np.asarray(
        [
            matrix[row, column]
            for row in range(len(matrix))
            for column in range(row, len(matrix))
        ],
        dtype=float,
    )


@dataclass(frozen=True)
class BlockDiagonalMetricDesign:
    """Quadratic-distance features partitioned into attribute blocks."""

    attributes: tuple[str, ...]
    categories: tuple[tuple[str, ...], ...]
    feature_entries: tuple[MatrixEntry, ...]
    block_dimensions: tuple[int, ...]
    cost_a: np.ndarray
    cost_b: np.ndarray

    def __post_init__(self) -> None:
        first = np.asarray(self.cost_a, dtype=float)
        second = np.asarray(self.cost_b, dtype=float)
        if first.shape != second.shape or first.ndim != 2:
            raise ValueError("Candidate cost matrices must be aligned and two-dimensional")
        if first.shape[1] != len(self.feature_entries):
            raise ValueError("Metric features do not align with candidate costs")
        if len(self.attributes) != len(self.categories):
            raise ValueError("Attributes and categories do not align")
        expected_dimensions = tuple(len(values) - 1 for values in self.categories)
        if self.block_dimensions != expected_dimensions:
            raise ValueError("Metric block dimensions do not align with categories")
        if not np.isfinite(first).all() or not np.isfinite(second).all():
            raise ValueError("Metric design contains non-finite values")
        object.__setattr__(self, "cost_a", first)
        object.__setattr__(self, "cost_b", second)

    @property
    def row_count(self) -> int:
        return len(self.cost_a)

    @property
    def difference(self) -> np.ndarray:
        return self.cost_b - self.cost_a

    @property
    def parameter_count(self) -> int:
        return len(self.feature_entries)

    @property
    def block_sizes(self) -> tuple[int, ...]:
        return tuple(
            dimension * (dimension + 1) // 2
            for dimension in self.block_dimensions
        )

    @property
    def block_slices(self) -> tuple[slice, ...]:
        return _block_slices(self.block_dimensions)


def build_block_diagonal_design(
    participant: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attributes: Sequence[str],
    category_profiles: pd.DataFrame | None = None,
) -> BlockDiagonalMetricDesign:
    """Construct squared-distance features for one PSD block per attribute."""
    names = tuple(attributes)
    p, a, b = _aligned_profiles(participant, candidate_a, candidate_b, names)
    category_frame = (
        pd.concat([p, a, b], ignore_index=True)
        if category_profiles is None
        else category_profiles.loc[:, list(names)].astype(str)
    )
    if category_frame.eq("").any().any():
        raise ValueError("Category profiles contain empty values")
    categories = tuple(
        tuple(sorted(category_frame[attribute].unique()))
        for attribute in names
    )
    if any(len(values) < 2 for values in categories):
        raise ValueError("Every metric attribute must have at least two levels")

    cost_a_blocks: list[np.ndarray] = []
    cost_b_blocks: list[np.ndarray] = []
    entries: list[MatrixEntry] = []
    dimensions: list[int] = []
    for attribute, values in zip(names, categories):
        participant_encoded = _reference_encode(
            p[attribute].to_numpy(str),
            values,
        )
        candidate_a_encoded = _reference_encode(
            a[attribute].to_numpy(str),
            values,
        )
        candidate_b_encoded = _reference_encode(
            b[attribute].to_numpy(str),
            values,
        )
        difference_a = participant_encoded - candidate_a_encoded
        difference_b = participant_encoded - candidate_b_encoded
        cost_a_blocks.append(_quadratic_features(difference_a))
        cost_b_blocks.append(_quadratic_features(difference_b))
        dimensions.append(len(values) - 1)
        for row, first in enumerate(values[1:]):
            for second in values[1 + row:]:
                entries.append((attribute, first, second))

    return BlockDiagonalMetricDesign(
        attributes=names,
        categories=categories,
        feature_entries=tuple(entries),
        block_dimensions=tuple(dimensions),
        cost_a=np.concatenate(cost_a_blocks, axis=1),
        cost_b=np.concatenate(cost_b_blocks, axis=1),
    )


def _project_blocks_to_psd(
    values: np.ndarray,
    dimensions: tuple[int, ...],
) -> tuple[np.ndarray, float]:
    """Remove only numerical negative eigenvalues from fitted PSD blocks."""
    projected: list[np.ndarray] = []
    maximum_raw_violation = 0.0
    for block_slice, dimension in zip(_block_slices(dimensions), dimensions):
        matrix = _matrix_from_upper(values[block_slice], dimension)
        eigenvalues, eigenvectors = np.linalg.eigh(matrix)
        maximum_raw_violation = max(
            maximum_raw_violation,
            max(0.0, -float(eigenvalues.min())),
        )
        clipped = np.maximum(eigenvalues, 0.0)
        with np.errstate(all="ignore"):
            psd_matrix = (eigenvectors * clipped) @ eigenvectors.T
        projected.append(_upper_from_matrix(psd_matrix))
    return np.concatenate(projected), maximum_raw_violation


@dataclass(frozen=True)
class BlockDiagonalMetricPredictor:
    """A fitted block-diagonal Mahalanobis pseudometric."""

    attributes: tuple[str, ...]
    categories: tuple[tuple[str, ...], ...]
    feature_entries: tuple[MatrixEntry, ...]
    block_dimensions: tuple[int, ...]
    weights: np.ndarray
    regularization_strength: float
    margin: float
    loss_function: str
    confidence_scale: float
    objective_value: float
    converged: bool
    iterations: int
    solver: str
    solver_status: str
    maximum_raw_psd_violation: float
    minimum_block_eigenvalue: float

    def __post_init__(self) -> None:
        values = np.asarray(self.weights, dtype=float)
        if values.shape != (len(self.feature_entries),):
            raise ValueError("Metric weights and matrix entries must align")
        if not np.isfinite(values).all():
            raise ValueError("Metric weights must be finite")
        minimum = min(
            float(np.linalg.eigvalsh(
                _matrix_from_upper(values[block_slice], dimension)
            ).min())
            for block_slice, dimension in zip(
                _block_slices(self.block_dimensions),
                self.block_dimensions,
            )
        )
        if minimum < -1e-8:
            raise ValueError("A fitted attribute block is not positive semidefinite")
        object.__setattr__(self, "weights", values)

    @property
    def parameter_count(self) -> int:
        return len(self.weights)

    @property
    def block_slices(self) -> tuple[slice, ...]:
        return _block_slices(self.block_dimensions)

    def block_matrix(self, attribute_index: int) -> np.ndarray:
        return _matrix_from_upper(
            self.weights[self.block_slices[attribute_index]],
            self.block_dimensions[attribute_index],
        )

    def decision_function(self, design: BlockDiagonalMetricDesign) -> np.ndarray:
        if (
            design.attributes != self.attributes
            or design.categories != self.categories
            or design.feature_entries != self.feature_entries
            or design.block_dimensions != self.block_dimensions
        ):
            raise ValueError("Prediction design does not match the fitted metric")
        with np.errstate(all="ignore"):
            score = design.difference @ self.weights
        if not np.isfinite(score).all():
            raise FloatingPointError("Metric prediction produced non-finite scores")
        return score

    def probability_score(self, design: BlockDiagonalMetricDesign) -> np.ndarray:
        return self.decision_function(design) * self.confidence_scale

    def category_distance_matrix(self, attribute_index: int) -> np.ndarray:
        values = self.categories[attribute_index]
        dimension = self.block_dimensions[attribute_index]
        matrix = self.block_matrix(attribute_index)
        encoded = np.vstack([
            np.zeros(dimension),
            np.eye(dimension),
        ])
        distances = np.zeros((len(values), len(values)), dtype=float)
        for first in range(len(values)):
            for second in range(first + 1, len(values)):
                difference = encoded[first] - encoded[second]
                squared = float(difference @ matrix @ difference)
                distance = float(np.sqrt(max(squared, 0.0)))
                distances[first, second] = distance
                distances[second, first] = distance
        return distances


def fit_block_diagonal_metric(
    design: BlockDiagonalMetricDesign,
    outcomes: Sequence[int] | np.ndarray,
    training_mask: np.ndarray | None = None,
    regularization_strength: float = 0.001,
    margin: float = 1.0,
    loss_function: str = "hinge",
    max_iter: int = 500,
    tolerance: float = 1e-7,
    solver: str = "CLARABEL",
    fallback_solver: str | None = "SCS",
) -> BlockDiagonalMetricPredictor:
    """Fit the convex PSD-block metric on selected comparison rows."""
    if regularization_strength <= 0:
        raise ValueError("regularization_strength must be positive")
    if loss_function not in LOSS_FUNCTIONS:
        raise ValueError(f"Unknown loss function: {loss_function}")
    if margin <= 0 or max_iter <= 0 or tolerance <= 0:
        raise ValueError("Optimization controls must be positive")
    y = np.asarray(outcomes, dtype=int)
    if y.shape != (design.row_count,) or not np.isin(y, [0, 1]).all():
        raise ValueError("Binary outcomes must align with the metric design")
    selected = (
        np.ones(len(y), dtype=bool)
        if training_mask is None
        else np.asarray(training_mask, dtype=bool)
    )
    if selected.shape != y.shape or not selected.any():
        raise ValueError("Training mask must select aligned comparisons")
    signed = 2 * y[selected] - 1

    weights = cp.Variable(design.parameter_count)
    matrices: list[cp.Expression] = []
    constraints: list[cp.Constraint] = []
    for block_slice, dimension in zip(
        design.block_slices,
        design.block_dimensions,
    ):
        matrix = _cvx_matrix_from_upper(weights[block_slice], dimension)
        matrices.append(matrix)
        constraints.append(matrix >> 0)
    scores = design.difference[selected] @ weights
    shortfalls = cp.pos(margin - cp.multiply(signed, scores))
    if loss_function == "hinge":
        empirical_loss = cp.sum(shortfalls) / int(selected.sum())
    else:
        empirical_loss = cp.sum_squares(shortfalls) / int(selected.sum())
    regularizer = 0.5 * regularization_strength * cp.sum(
        cp.hstack([cp.sum_squares(matrix) for matrix in matrices])
    )
    problem = cp.Problem(cp.Minimize(empirical_loss + regularizer), constraints)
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
    elif solver_name == "SCS":
        solver_options = {
            "max_iters": max_iter,
            "eps": tolerance,
        }
    solver_used = solver_name
    try:
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                category=RuntimeWarning,
                module=r"cvxpy\..*",
            )
            warnings.filterwarnings(
                "ignore",
                message=r"Solution may be inaccurate.*",
                category=UserWarning,
                module=r"cvxpy\..*",
            )
            problem.solve(solver=solver_name, verbose=False, **solver_options)
            if (
                problem.status != cp.OPTIMAL
                and solver_name == "CLARABEL"
                and fallback_solver is not None
                and fallback_solver.upper() == "SCS"
                and "SCS" in cp.installed_solvers()
            ):
                solver_used = "SCS"
                problem.solve(
                    solver="SCS",
                    verbose=False,
                    max_iters=max(5000, 20 * max_iter),
                    eps=max(tolerance, 1e-6),
                )
    except cp.error.SolverError as error:
        raise RuntimeError("Block-diagonal PSD-metric optimization failed") from error
    accepted = {cp.OPTIMAL, cp.OPTIMAL_INACCURATE}
    if (
        problem.status not in accepted
        or weights.value is None
        or not np.isfinite(weights.value).all()
    ):
        raise RuntimeError(
            f"Block-diagonal PSD-metric optimization failed: {problem.status}"
        )
    fitted, raw_violation = _project_blocks_to_psd(
        np.asarray(weights.value, dtype=float),
        design.block_dimensions,
    )
    if raw_violation > max(1e-5, 10 * tolerance):
        raise RuntimeError("Conic solution violates a PSD block constraint")
    minimum_eigenvalue = min(
        float(np.linalg.eigvalsh(
            _matrix_from_upper(fitted[block_slice], dimension)
        ).min())
        for block_slice, dimension in zip(
            design.block_slices,
            design.block_dimensions,
        )
    )
    with np.errstate(all="ignore"):
        raw_scores = design.difference[selected] @ fitted
    shortfalls = np.maximum(0.0, margin - signed * raw_scores)
    fitted_loss = (
        float(shortfalls.mean())
        if loss_function == "hinge"
        else float(np.square(shortfalls).mean())
    )
    frobenius_squared = sum(
        float(np.sum(_matrix_from_upper(
            fitted[block_slice],
            dimension,
        ) ** 2))
        for block_slice, dimension in zip(
            design.block_slices,
            design.block_dimensions,
        )
    )
    objective_value = float(
        fitted_loss
        + 0.5 * regularization_strength * frobenius_squared
    )
    confidence_scale = _fit_probability_scale(raw_scores, y[selected])
    if confidence_scale <= 0:
        raise RuntimeError("Probability calibration would alter metric choices")
    solver_stats = problem.solver_stats
    iterations = int(solver_stats.num_iters or 0)
    return BlockDiagonalMetricPredictor(
        attributes=design.attributes,
        categories=design.categories,
        feature_entries=design.feature_entries,
        block_dimensions=design.block_dimensions,
        weights=fitted,
        regularization_strength=regularization_strength,
        margin=margin,
        loss_function=loss_function,
        confidence_scale=confidence_scale,
        objective_value=objective_value,
        converged=problem.status == cp.OPTIMAL,
        iterations=iterations,
        solver=solver_used,
        solver_status=str(problem.status),
        maximum_raw_psd_violation=raw_violation,
        minimum_block_eigenvalue=minimum_eigenvalue,
    )
