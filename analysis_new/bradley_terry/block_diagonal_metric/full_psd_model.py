"""Full cross-attribute Mahalanobis metric learned with hinge loss.

Unlike the block-diagonal model, this model learns one PSD matrix over the
concatenated attribute-contrast representation.  Off-diagonal blocks capture
interactions between mismatches on different attributes while the square root
of the quadratic form remains a symmetric Mahalanobis pseudometric.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import warnings

import cvxpy as cp
import numpy as np
import pandas as pd
from scipy.linalg import helmert

from bradley_terry.block_diagonal_metric.model import (
    LOSS_FUNCTIONS,
    _quadratic_features,
)
from bradley_terry.large_margin_l1.model import _fit_probability_scale


def _aligned_profiles(
    participant: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attributes: tuple[str, ...],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if not attributes:
        raise ValueError("At least one attribute is required")
    if not (len(participant) == len(candidate_a) == len(candidate_b)):
        raise ValueError("Profile rows must align")
    frames: list[pd.DataFrame] = []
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
        frames.append(selected)
    return frames[0], frames[1], frames[2]


def _orthonormal_encode(
    values: np.ndarray,
    categories: tuple[str, ...],
) -> np.ndarray:
    """Use an orthonormal contrast basis, invariant to reference choice."""
    basis = helmert(len(categories), full=False).T
    lookup = {category: index for index, category in enumerate(categories)}
    try:
        indices = np.asarray([lookup[value] for value in values], dtype=int)
    except KeyError as error:
        raise ValueError(f"Unknown category in full PSD design: {error}") from error
    return basis[indices]


def _upper_from_matrix(matrix: np.ndarray) -> np.ndarray:
    return np.asarray([
        matrix[row, column]
        for row in range(len(matrix))
        for column in range(row, len(matrix))
    ])


def _project_psd(matrix: np.ndarray) -> tuple[np.ndarray, float]:
    symmetric = 0.5 * (matrix + matrix.T)
    eigenvalues, eigenvectors = np.linalg.eigh(symmetric)
    violation = max(0.0, -float(eigenvalues.min()))
    with np.errstate(all="ignore"):
        projected = (eigenvectors * np.maximum(eigenvalues, 0.0)) @ eigenvectors.T
    return projected, violation


@dataclass(frozen=True)
class FullPSDMetricDesign:
    """Full quadratic-distance features over concatenated contrasts."""

    attributes: tuple[str, ...]
    categories: tuple[tuple[str, ...], ...]
    coordinate_names: tuple[str, ...]
    attribute_slices: tuple[slice, ...]
    cost_a: np.ndarray
    cost_b: np.ndarray

    def __post_init__(self) -> None:
        first = np.asarray(self.cost_a, dtype=float)
        second = np.asarray(self.cost_b, dtype=float)
        expected = self.dimension * (self.dimension + 1) // 2
        if first.shape != second.shape or first.ndim != 2:
            raise ValueError("Full PSD cost features must align")
        if first.shape[1] != expected:
            raise ValueError("Quadratic features do not match coordinate dimension")
        if not np.isfinite(first).all() or not np.isfinite(second).all():
            raise ValueError("Full PSD design contains non-finite values")
        object.__setattr__(self, "cost_a", first)
        object.__setattr__(self, "cost_b", second)

    @property
    def row_count(self) -> int:
        return len(self.cost_a)

    @property
    def dimension(self) -> int:
        return len(self.coordinate_names)

    @property
    def parameter_count(self) -> int:
        return self.dimension * (self.dimension + 1) // 2

    @property
    def difference(self) -> np.ndarray:
        return self.cost_b - self.cost_a


def build_full_psd_design(
    participant: pd.DataFrame,
    candidate_a: pd.DataFrame,
    candidate_b: pd.DataFrame,
    attributes: Sequence[str],
    category_profiles: pd.DataFrame | None = None,
) -> FullPSDMetricDesign:
    """Build full cross-attribute quadratic-distance features."""
    names = tuple(attributes)
    p, a, b = _aligned_profiles(participant, candidate_a, candidate_b, names)
    category_frame = (
        pd.concat([p, a, b], ignore_index=True)
        if category_profiles is None
        else category_profiles.loc[:, list(names)].astype(str)
    )
    categories = tuple(
        tuple(sorted(category_frame[attribute].unique()))
        for attribute in names
    )
    if any(len(values) < 2 for values in categories):
        raise ValueError("Every full-PSD attribute needs at least two levels")

    p_blocks: list[np.ndarray] = []
    a_blocks: list[np.ndarray] = []
    b_blocks: list[np.ndarray] = []
    coordinate_names: list[str] = []
    attribute_slices: list[slice] = []
    start = 0
    for attribute, values in zip(names, categories):
        p_blocks.append(_orthonormal_encode(p[attribute].to_numpy(str), values))
        a_blocks.append(_orthonormal_encode(a[attribute].to_numpy(str), values))
        b_blocks.append(_orthonormal_encode(b[attribute].to_numpy(str), values))
        width = len(values) - 1
        attribute_slices.append(slice(start, start + width))
        coordinate_names.extend(
            f"{attribute}::contrast_{index + 1}"
            for index in range(width)
        )
        start += width
    p_encoded = np.concatenate(p_blocks, axis=1)
    a_encoded = np.concatenate(a_blocks, axis=1)
    b_encoded = np.concatenate(b_blocks, axis=1)
    return FullPSDMetricDesign(
        attributes=names,
        categories=categories,
        coordinate_names=tuple(coordinate_names),
        attribute_slices=tuple(attribute_slices),
        cost_a=_quadratic_features(p_encoded - a_encoded),
        cost_b=_quadratic_features(p_encoded - b_encoded),
    )


@dataclass(frozen=True)
class FullPSDMetricPredictor:
    """Fitted full Mahalanobis pseudometric."""

    attributes: tuple[str, ...]
    categories: tuple[tuple[str, ...], ...]
    coordinate_names: tuple[str, ...]
    matrix: np.ndarray
    loss_function: str
    regularization_strength: float
    margin: float
    confidence_scale: float
    objective_value: float
    converged: bool
    iterations: int
    solver: str
    solver_status: str
    maximum_raw_psd_violation: float
    minimum_eigenvalue: float

    def __post_init__(self) -> None:
        matrix = np.asarray(self.matrix, dtype=float)
        if matrix.shape != (len(self.coordinate_names), len(self.coordinate_names)):
            raise ValueError("Full metric matrix has the wrong shape")
        if not np.isfinite(matrix).all():
            raise ValueError("Full metric matrix contains non-finite values")
        if not np.allclose(matrix, matrix.T, atol=1e-8):
            raise ValueError("Full metric matrix is not symmetric")
        if float(np.linalg.eigvalsh(matrix).min()) < -1e-8:
            raise ValueError("Full metric matrix is not PSD")
        object.__setattr__(self, "matrix", matrix)

    @property
    def dimension(self) -> int:
        return len(self.coordinate_names)

    @property
    def parameter_count(self) -> int:
        return self.dimension * (self.dimension + 1) // 2

    @property
    def upper_weights(self) -> np.ndarray:
        return _upper_from_matrix(self.matrix)

    def decision_function(self, design: FullPSDMetricDesign) -> np.ndarray:
        if (
            design.attributes != self.attributes
            or design.categories != self.categories
            or design.coordinate_names != self.coordinate_names
        ):
            raise ValueError("Prediction design does not match full PSD metric")
        with np.errstate(all="ignore"):
            scores = design.difference @ self.upper_weights
        if not np.isfinite(scores).all():
            raise FloatingPointError("Full metric produced non-finite scores")
        return scores

    def probability_score(self, design: FullPSDMetricDesign) -> np.ndarray:
        return self.decision_function(design) * self.confidence_scale


def fit_full_psd_metric(
    design: FullPSDMetricDesign,
    outcomes: Sequence[int] | np.ndarray,
    training_mask: np.ndarray | None = None,
    regularization_strength: float = 0.01,
    margin: float = 1.0,
    loss_function: str = "squared_hinge",
    max_iter: int = 500,
    tolerance: float = 1e-7,
    solver: str = "CLARABEL",
) -> FullPSDMetricPredictor:
    """Fit the convex full PSD Mahalanobis metric."""
    if regularization_strength <= 0:
        raise ValueError("Regularization strength must be positive")
    if loss_function not in LOSS_FUNCTIONS:
        raise ValueError(f"Unknown loss function: {loss_function}")
    if margin <= 0 or max_iter <= 0 or tolerance <= 0:
        raise ValueError("Optimization controls must be positive")
    y = np.asarray(outcomes, dtype=int)
    if y.shape != (design.row_count,) or not np.isin(y, [0, 1]).all():
        raise ValueError("Binary outcomes must align with full PSD design")
    selected = (
        np.ones(len(y), dtype=bool)
        if training_mask is None
        else np.asarray(training_mask, dtype=bool)
    )
    if selected.shape != y.shape or not selected.any():
        raise ValueError("Training mask must select aligned comparisons")
    signed = 2 * y[selected] - 1

    matrix = cp.Variable((design.dimension, design.dimension), PSD=True)
    upper = cp.hstack([
        matrix[row, column]
        for row in range(design.dimension)
        for column in range(row, design.dimension)
    ])
    scores = design.difference[selected] @ upper
    shortfalls = cp.pos(margin - cp.multiply(signed, scores))
    empirical_loss = (
        cp.sum(shortfalls) / int(selected.sum())
        if loss_function == "hinge"
        else cp.sum_squares(shortfalls) / int(selected.sum())
    )
    objective = empirical_loss + (
        0.5 * regularization_strength * cp.sum_squares(matrix)
    )
    problem = cp.Problem(cp.Minimize(objective))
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
            problem.solve(solver=solver_name, verbose=False, **solver_options)
    except cp.error.SolverError as error:
        raise RuntimeError("Full PSD optimization failed") from error
    if (
        problem.status not in {cp.OPTIMAL, cp.OPTIMAL_INACCURATE}
        or matrix.value is None
        or not np.isfinite(matrix.value).all()
    ):
        raise RuntimeError(f"Full PSD optimization failed: {problem.status}")
    fitted, raw_violation = _project_psd(np.asarray(matrix.value, dtype=float))
    if raw_violation > max(1e-5, 10 * tolerance):
        raise RuntimeError("Full solution violates its PSD constraint")
    minimum_eigenvalue = float(np.linalg.eigvalsh(fitted).min())
    upper_values = _upper_from_matrix(fitted)
    with np.errstate(all="ignore"):
        raw_scores = design.difference[selected] @ upper_values
    shortfall_values = np.maximum(0.0, margin - signed * raw_scores)
    empirical_value = (
        float(shortfall_values.mean())
        if loss_function == "hinge"
        else float(np.square(shortfall_values).mean())
    )
    objective_value = float(
        empirical_value
        + 0.5 * regularization_strength * np.sum(fitted ** 2)
    )
    confidence_scale = _fit_probability_scale(raw_scores, y[selected])
    if confidence_scale <= 0:
        raise RuntimeError("Calibration would alter full metric choices")
    return FullPSDMetricPredictor(
        attributes=design.attributes,
        categories=design.categories,
        coordinate_names=design.coordinate_names,
        matrix=fitted,
        loss_function=loss_function,
        regularization_strength=regularization_strength,
        margin=margin,
        confidence_scale=confidence_scale,
        objective_value=objective_value,
        converged=problem.status == cp.OPTIMAL,
        iterations=int(problem.solver_stats.num_iters or 0),
        solver=solver_name,
        solver_status=str(problem.status),
        maximum_raw_psd_violation=raw_violation,
        minimum_eigenvalue=minimum_eigenvalue,
    )
