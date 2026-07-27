"""Trainer and predictor for a practical categorical mixed-logit model.

The fixed portion is the project's conditional Bradley--Terry specification:

    f_it = beta' D(c_i, a_it, b_it)

where ``D`` contains alternative one-hot differences and the configured
participant-by-alternative interactions.  Compact respondent-specific random
slopes are added for exact age, gender, and region match differences:

    logit P(a_it chosen | u_i) = f_it + s_it' u_i
    u_i ~ Normal(0, Sigma).

The model is fitted by a Laplace empirical-Bayes approximation.  Fixed
coefficients and participant random-effect modes are optimized jointly under
a Gaussian penalty, and ``Sigma`` is updated from the modes plus their local
Laplace posterior covariance.  This avoids a new probabilistic-programming
dependency while retaining the defining mixed-logit behavior.

For a new participant, predictions integrate over ``Normal(0, Sigma)`` using
one-dimensional Gauss--Hermite quadrature.  Although there are three random
slopes, ``s_it' u_i`` is univariate normal with variance
``s_it' Sigma s_it``.  No held-out participant mode is estimated or used.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import joblib
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, roots_hermitenorm

from bradley_terry.model import (
    INTERACTION_MODES,
    ConditionalBradleyTerryPredictor,
    ConditionalBradleyTerryTrainer,
    symmetric_accuracy,
)


DEFAULT_RANDOM_SLOPE_ATTRIBUTES = ("age_group", "gender", "region")


def _profile_frame(
    values: pd.DataFrame,
    attributes: tuple[str, ...],
    role: str,
) -> pd.DataFrame:
    missing = [attribute for attribute in attributes if attribute not in values]
    if missing:
        raise ValueError(f"{role} profile is missing columns: {missing}")
    frame = values.loc[:, attributes].copy()
    if frame.isna().any().any() or (frame.astype(str) == "").any().any():
        raise ValueError(f"{role} profile contains missing categorical values")
    return frame.astype(str)


def _random_slope_design(
    participant_profiles: pd.DataFrame,
    profile_a: pd.DataFrame,
    profile_b: pd.DataFrame,
    random_slope_attributes: tuple[str, ...],
) -> np.ndarray:
    """Return exact-match(a) minus exact-match(b) for each random attribute."""
    if not random_slope_attributes:
        return np.empty((len(participant_profiles), 0), dtype=float)
    columns = []
    for attribute in random_slope_attributes:
        participant = participant_profiles[attribute].astype(str).to_numpy()
        alternative_a = profile_a[attribute].astype(str).to_numpy()
        alternative_b = profile_b[attribute].astype(str).to_numpy()
        columns.append(
            (participant == alternative_a).astype(float)
            - (participant == alternative_b).astype(float)
        )
    return np.column_stack(columns)


def _nearest_positive_definite(
    covariance: np.ndarray,
    minimum_variance: float,
    maximum_variance: float,
) -> np.ndarray:
    """Symmetrize and eigenvalue-clip a small covariance estimate."""
    symmetric = (covariance + covariance.T) / 2.0
    values, vectors = np.linalg.eigh(symmetric)
    values = np.clip(values, minimum_variance, maximum_variance)
    return (vectors * values) @ vectors.T


@dataclass
class MixedLogitPredictor:
    """Fitted fixed effects, population heterogeneity, and training modes."""

    attributes: tuple[str, ...]
    random_slope_attributes: tuple[str, ...]
    fixed_predictor: ConditionalBradleyTerryPredictor
    fixed_coefficients: np.ndarray
    random_covariance: np.ndarray
    respondent_levels: tuple[str, ...]
    random_effect_modes: np.ndarray
    quadrature_points: int = 15

    def _inputs(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> tuple[np.ndarray, np.ndarray]:
        participant = _profile_frame(
            participant_profiles, self.attributes, "participant"
        )
        alternative_a = _profile_frame(profile_a, self.attributes, "alternative a")
        alternative_b = _profile_frame(profile_b, self.attributes, "alternative b")
        if not (len(participant) == len(alternative_a) == len(alternative_b)):
            raise ValueError("participant, alternative-a, and alternative-b rows must align")
        fixed_design = self.fixed_predictor._design(  # noqa: SLF001
            participant, alternative_a, alternative_b
        )
        random_design = _random_slope_design(
            participant,
            alternative_a,
            alternative_b,
            self.random_slope_attributes,
        )
        return fixed_design, random_design

    def fixed_linear_predictor(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> np.ndarray:
        """Return the population-mean utility difference before mixing."""
        fixed_design, _ = self._inputs(
            participant_profiles, profile_a, profile_b
        )
        with np.errstate(all="ignore"):
            score = np.asarray(
                fixed_design @ self.fixed_coefficients,
                dtype=float,
            )
        if not np.isfinite(score).all():
            raise FloatingPointError(
                "Mixed-logit fixed prediction produced non-finite values"
            )
        return score

    def predict_proba_a(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
        respondent_ids: Sequence[str] | np.ndarray | None = None,
        conditional: bool = False,
    ) -> np.ndarray:
        """Return P(a chosen).

        The default is the population prediction appropriate for new,
        respondent-held-out people and integrates over the fitted random-effect
        distribution.  ``conditional=True`` instead uses modes for known
        training respondents and requires ``respondent_ids``.
        """
        fixed_design, random_design = self._inputs(
            participant_profiles, profile_a, profile_b
        )
        with np.errstate(all="ignore"):
            fixed_score = np.asarray(
                fixed_design @ self.fixed_coefficients,
                dtype=float,
            )
        if not np.isfinite(fixed_score).all():
            raise FloatingPointError(
                "Mixed-logit fixed prediction produced non-finite values"
            )
        if conditional:
            if respondent_ids is None:
                raise ValueError("respondent_ids are required for conditional prediction")
            ids = np.asarray(respondent_ids, dtype=str)
            if ids.ndim != 1 or len(ids) != len(fixed_score):
                raise ValueError("respondent_ids must align with the profile rows")
            index = {value: position for position, value in enumerate(self.respondent_levels)}
            unknown = sorted(set(ids) - set(index))
            if unknown:
                raise ValueError(
                    "Conditional random effects are unavailable for respondents: "
                    + ", ".join(unknown[:5])
                )
            modes = self.random_effect_modes[
                np.fromiter((index[value] for value in ids), dtype=int, count=len(ids))
            ]
            probability = expit(
                fixed_score + np.einsum("ij,ij->i", random_design, modes)
            )
            if not np.isfinite(probability).all():
                raise FloatingPointError(
                    "Conditional mixed-logit prediction is non-finite"
                )
            return probability

        variance = np.einsum(
            "ij,jk,ik->i",
            random_design,
            self.random_covariance,
            random_design,
        )
        variance = np.maximum(variance, 0.0)
        nodes, weights = roots_hermitenorm(self.quadrature_points)
        with np.errstate(all="ignore"):
            probabilities = expit(
                fixed_score[:, None]
                + np.sqrt(variance)[:, None] * nodes[None, :]
            )
            integrated = np.asarray(
                probabilities @ (weights / np.sqrt(2.0 * np.pi)),
                dtype=float,
            )
        if not np.isfinite(integrated).all():
            raise FloatingPointError(
                "Population-integrated mixed-logit prediction is non-finite"
            )
        return integrated

    def decision_function(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
        respondent_ids: Sequence[str] | np.ndarray | None = None,
        conditional: bool = False,
    ) -> np.ndarray:
        """Return the log odds corresponding to the requested prediction."""
        probability = self.predict_proba_a(
            participant_profiles,
            profile_a,
            profile_b,
            respondent_ids=respondent_ids,
            conditional=conditional,
        )
        epsilon = np.finfo(float).eps
        clipped = np.clip(probability, epsilon, 1.0 - epsilon)
        return np.log(clipped) - np.log1p(-clipped)

    def predict(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
        respondent_ids: Sequence[str] | np.ndarray | None = None,
        conditional: bool = False,
    ) -> np.ndarray:
        """Predict 1 for a, 0 for b, and -1 for an exact probability tie."""
        probability = self.predict_proba_a(
            participant_profiles,
            profile_a,
            profile_b,
            respondent_ids=respondent_ids,
            conditional=conditional,
        )
        return np.where(
            np.isclose(probability, 0.5, atol=1e-12, rtol=0.0),
            -1,
            (probability > 0.5).astype(int),
        )

    def score(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
        y: Sequence[int] | np.ndarray,
        respondent_ids: Sequence[str] | np.ndarray | None = None,
        conditional: bool = False,
    ) -> float:
        """Return symmetric accuracy, with exact ties worth half a point."""
        scores = self.decision_function(
            participant_profiles,
            profile_a,
            profile_b,
            respondent_ids=respondent_ids,
            conditional=conditional,
        )
        accuracy, _ = symmetric_accuracy(y, scores)
        return accuracy

    @property
    def fixed_effects(self) -> pd.Series:
        """Return fixed coefficients indexed by conditional-BT feature name."""
        return pd.Series(
            self.fixed_coefficients,
            index=self.fixed_predictor.design_feature_names,
            name="coefficient",
        )

    @property
    def random_effect_standard_deviations(self) -> pd.Series:
        """Return population standard deviations for compact random slopes."""
        return pd.Series(
            np.sqrt(np.diag(self.random_covariance)),
            index=self.random_slope_attributes,
            name="standard_deviation",
        )

    @property
    def random_effect_correlations(self) -> pd.DataFrame:
        """Return the population correlation matrix of random slopes."""
        standard_deviation = np.sqrt(np.diag(self.random_covariance))
        denominator = np.outer(standard_deviation, standard_deviation)
        return pd.DataFrame(
            self.random_covariance / denominator,
            index=self.random_slope_attributes,
            columns=self.random_slope_attributes,
        )

    def save(self, path: str | Path) -> None:
        """Serialize the complete reusable predictor."""
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, destination)

    @classmethod
    def load(cls, path: str | Path) -> "MixedLogitPredictor":
        """Load a predictor created by :meth:`save`."""
        predictor = joblib.load(Path(path))
        if not isinstance(predictor, cls):
            raise TypeError(f"Serialized object is not {cls.__name__}")
        return predictor


@dataclass(frozen=True)
class MixedLogitTrainer:
    """Fit a Laplace empirical-Bayes mixed logit without a random intercept."""

    attributes: tuple[str, ...]
    interaction_mode: str = "same_attribute"
    random_slope_attributes: tuple[str, ...] = DEFAULT_RANDOM_SLOPE_ATTRIBUTES
    regularization_c: float = 1.0
    initial_random_sd: float = 0.5
    em_iterations: int = 3
    covariance_damping: float = 0.5
    minimum_random_variance: float = 1e-4
    maximum_random_variance: float = 9.0
    optimizer_max_iter: int = 250
    optimizer_tolerance: float = 1e-7
    quadrature_points: int = 15

    def __post_init__(self) -> None:
        if not self.attributes:
            raise ValueError("At least one attribute is required")
        if self.interaction_mode not in INTERACTION_MODES:
            raise ValueError(f"interaction_mode must be one of {INTERACTION_MODES}")
        if not self.random_slope_attributes:
            raise ValueError("At least one random-slope attribute is required")
        missing = set(self.random_slope_attributes) - set(self.attributes)
        if missing:
            raise ValueError(
                f"Random-slope attributes are not modeled attributes: {sorted(missing)}"
            )
        if self.regularization_c <= 0 or self.initial_random_sd <= 0:
            raise ValueError("regularization_c and initial_random_sd must be positive")
        if self.em_iterations <= 0 or self.optimizer_max_iter <= 0:
            raise ValueError("iteration counts must be positive")
        if not 0 < self.covariance_damping <= 1:
            raise ValueError("covariance_damping must lie in (0, 1]")
        if not (
            0 < self.minimum_random_variance < self.maximum_random_variance
        ):
            raise ValueError("random-variance bounds must be positive and ordered")
        if self.quadrature_points < 3:
            raise ValueError("quadrature_points must be at least 3")

    def fit(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
        y: Sequence[int] | np.ndarray,
        respondent_ids: Sequence[str] | np.ndarray,
        category_profiles: pd.DataFrame | None = None,
    ) -> tuple[MixedLogitPredictor, dict]:
        """Fit fixed effects, random-effect modes, and their covariance."""
        participant = _profile_frame(
            participant_profiles, self.attributes, "participant"
        )
        alternative_a = _profile_frame(profile_a, self.attributes, "alternative a")
        alternative_b = _profile_frame(profile_b, self.attributes, "alternative b")
        observed = np.asarray(y, dtype=int)
        ids = np.asarray(respondent_ids, dtype=str)
        if not (
            len(participant)
            == len(alternative_a)
            == len(alternative_b)
            == len(observed)
            == len(ids)
        ):
            raise ValueError("All training inputs must contain the same number of rows")
        if not np.isin(observed, [0, 1]).all() or len(np.unique(observed)) != 2:
            raise ValueError("Training outcomes must contain both binary classes")

        fixed_predictor = ConditionalBradleyTerryTrainer(
            attributes=self.attributes,
            interaction_mode=self.interaction_mode,
            regularization_c=self.regularization_c,
            max_iter=max(1000, self.optimizer_max_iter),
            tolerance=self.optimizer_tolerance,
        ).fit(
            participant,
            alternative_a,
            alternative_b,
            observed,
            category_profiles=category_profiles,
        )
        fixed_design = fixed_predictor._design(  # noqa: SLF001
            participant, alternative_a, alternative_b
        )
        random_design = _random_slope_design(
            participant,
            alternative_a,
            alternative_b,
            self.random_slope_attributes,
        )
        respondent_levels, group = np.unique(ids, return_inverse=True)
        fixed_count = fixed_design.shape[1]
        random_count = random_design.shape[1]
        respondent_count = len(respondent_levels)
        fixed_coefficients = fixed_predictor.classifier.coef_[0].copy()
        random_modes = np.zeros((respondent_count, random_count), dtype=float)
        covariance = (
            np.eye(random_count, dtype=float) * self.initial_random_sd**2
        )
        history: list[dict] = []

        for iteration in range(self.em_iterations):
            inverse_covariance = np.linalg.inv(covariance)
            initial = np.concatenate([fixed_coefficients, random_modes.ravel()])

            def objective_and_gradient(parameters: np.ndarray):
                fixed = parameters[:fixed_count]
                modes = parameters[fixed_count:].reshape(
                    respondent_count, random_count
                )
                # Some macOS Accelerate/NumPy builds leave floating-point
                # status flags set during otherwise finite matrix products.
                # Suppress those low-level warnings during line search and
                # validate every accepted result explicitly below.
                with np.errstate(all="ignore"):
                    logits = fixed_design @ fixed + np.einsum(
                        "ij,ij->i", random_design, modes[group]
                    )
                    residual = expit(logits) - observed
                    loss = float(
                        np.logaddexp(0.0, logits).sum()
                        - observed @ logits
                        + 0.5 * (fixed @ fixed) / self.regularization_c
                        + 0.5 * np.einsum(
                            "ij,jk,ik->", modes, inverse_covariance, modes
                        )
                    )
                    fixed_gradient = (
                        fixed_design.T @ residual
                        + fixed / self.regularization_c
                    )
                    random_gradient = modes @ inverse_covariance
                    np.add.at(
                        random_gradient,
                        group,
                        residual[:, None] * random_design,
                    )
                    gradient = np.concatenate(
                        [fixed_gradient, random_gradient.ravel()]
                    )
                return loss, gradient

            optimization = minimize(
                objective_and_gradient,
                initial,
                method="L-BFGS-B",
                jac=True,
                options={
                    "maxiter": self.optimizer_max_iter,
                    "ftol": self.optimizer_tolerance,
                    "gtol": self.optimizer_tolerance,
                    "maxls": 40,
                },
            )
            parameters = optimization.x
            fixed_coefficients = parameters[:fixed_count]
            random_modes = parameters[fixed_count:].reshape(
                respondent_count, random_count
            )

            with np.errstate(all="ignore"):
                logits = fixed_design @ fixed_coefficients + np.einsum(
                    "ij,ij->i", random_design, random_modes[group]
                )
            if not np.isfinite(logits).all():
                raise FloatingPointError(
                    "Mixed-logit accepted solution has non-finite logits"
                )
            weights = expit(logits) * expit(-logits)
            posterior_second_moment = np.zeros_like(covariance)
            for respondent_index in range(respondent_count):
                selected = group == respondent_index
                slopes = random_design[selected]
                hessian = inverse_covariance + (
                    slopes.T * weights[selected]
                ) @ slopes
                posterior_covariance = np.linalg.inv(hessian)
                mode = random_modes[respondent_index]
                posterior_second_moment += (
                    np.outer(mode, mode) + posterior_covariance
                )
            estimated_covariance = (
                posterior_second_moment / respondent_count
            )
            estimated_covariance = _nearest_positive_definite(
                estimated_covariance,
                self.minimum_random_variance,
                self.maximum_random_variance,
            )
            covariance = (
                (1.0 - self.covariance_damping) * covariance
                + self.covariance_damping * estimated_covariance
            )
            covariance = _nearest_positive_definite(
                covariance,
                self.minimum_random_variance,
                self.maximum_random_variance,
            )
            history.append(
                {
                    "iteration": iteration + 1,
                    "optimizer_success": bool(optimization.success),
                    "optimizer_status": int(optimization.status),
                    "optimizer_message": str(optimization.message),
                    "optimizer_iterations": int(optimization.nit),
                    "objective": float(optimization.fun),
                    "random_standard_deviations": np.sqrt(
                        np.diag(covariance)
                    ).tolist(),
                }
            )
            if not np.isfinite(parameters).all() or not np.isfinite(covariance).all():
                raise FloatingPointError("Mixed-logit fit produced non-finite values")

        predictor = MixedLogitPredictor(
            attributes=self.attributes,
            random_slope_attributes=self.random_slope_attributes,
            fixed_predictor=fixed_predictor,
            fixed_coefficients=fixed_coefficients,
            random_covariance=covariance,
            respondent_levels=tuple(str(value) for value in respondent_levels),
            random_effect_modes=random_modes,
            quadrature_points=self.quadrature_points,
        )
        diagnostics = {
            "estimation": "Laplace empirical Bayes with covariance moment updates",
            "history": history,
            "fixed_parameter_count": fixed_count,
            "random_slope_count": random_count,
            "training_random_effect_modes": respondent_count * random_count,
            "population_covariance_parameters": random_count * (random_count + 1) // 2,
        }
        return predictor, diagnostics
