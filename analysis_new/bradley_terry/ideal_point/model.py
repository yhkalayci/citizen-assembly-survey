"""Trainer and predictor for an attribute-informed ideal-point choice model.

For participant attributes ``z`` and alternatives ``x_a`` and ``x_b``,

    p = z A
    q_a = x_a C
    q_b = x_b C

and the pairwise score is

    -||p-q_a||^2 + ||p-q_b||^2 + gamma' (x_a-x_b).

The participant position is therefore always generated from observed profile
attributes.  The model has no respondent-ID embedding and can predict for
respondents that were entirely held out during training.

SciPy L-BFGS with analytic gradients is used instead of requiring PyTorch,
which is not part of the project's locked environment.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import joblib
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.preprocessing import OneHotEncoder


def _as_profile_frame(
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


def _check_aligned(
    participant: pd.DataFrame,
    alternative_a: pd.DataFrame,
    alternative_b: pd.DataFrame,
) -> None:
    if not (len(participant) == len(alternative_a) == len(alternative_b)):
        raise ValueError("participant and alternative profile rows must align")


def _unpack_parameters(
    parameters: np.ndarray,
    encoded_dim: int,
    latent_dim: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mapping_size = encoded_dim * latent_dim
    participant_map = parameters[:mapping_size].reshape(encoded_dim, latent_dim)
    candidate_map = parameters[mapping_size : 2 * mapping_size].reshape(
        encoded_dim, latent_dim
    )
    candidate_utility = parameters[2 * mapping_size :]
    return participant_map, candidate_map, candidate_utility


def _scores_from_encoded(
    participant: np.ndarray,
    alternative_a: np.ndarray,
    alternative_b: np.ndarray,
    participant_map: np.ndarray,
    candidate_map: np.ndarray,
    candidate_utility: np.ndarray,
) -> np.ndarray:
    # Some macOS Accelerate builds leave floating-point status flags set after
    # matrix products even when the returned values are finite.
    with np.errstate(all="ignore"):
        p = participant @ participant_map
        q_a = alternative_a @ candidate_map
        q_b = alternative_b @ candidate_map
        return (
            -np.square(p - q_a).sum(axis=1)
            + np.square(p - q_b).sum(axis=1)
            + (alternative_a - alternative_b) @ candidate_utility
        )


def _objective_and_gradient(
    parameters: np.ndarray,
    participant: np.ndarray,
    alternative_a: np.ndarray,
    alternative_b: np.ndarray,
    y: np.ndarray,
    latent_dim: int,
    regularization_strength: float,
) -> tuple[float, np.ndarray]:
    """Return mean penalized log loss and its analytic gradient."""
    encoded_dim = participant.shape[1]
    participant_map, candidate_map, candidate_utility = _unpack_parameters(
        parameters, encoded_dim, latent_dim
    )
    with np.errstate(all="ignore"):
        p = participant @ participant_map
        q_a = alternative_a @ candidate_map
        q_b = alternative_b @ candidate_map
        difference = alternative_a - alternative_b
        scores = (
            -np.square(p - q_a).sum(axis=1)
            + np.square(p - q_b).sum(axis=1)
            + difference @ candidate_utility
        )
        signed_outcome = 2.0 * y - 1.0
        loss = float(np.logaddexp(0.0, -signed_outcome * scores).mean())
        residual = (expit(scores) - y) / len(y)

        participant_gradient = participant.T @ (
            residual[:, None] * 2.0 * (q_a - q_b)
        )
        candidate_gradient = (
            alternative_a.T @ (residual[:, None] * 2.0 * (p - q_a))
            + alternative_b.T @ (residual[:, None] * 2.0 * (q_b - p))
        )
        utility_gradient = difference.T @ residual
        gradient = np.concatenate(
            [
                participant_gradient.ravel(),
                candidate_gradient.ravel(),
                utility_gradient,
            ]
        )

    if regularization_strength:
        loss += 0.5 * regularization_strength * float(parameters @ parameters)
        gradient += regularization_strength * parameters
    return loss, gradient


@dataclass
class IdealPointPredictor:
    """A fitted attribute-informed ideal-point predictor."""

    attributes: tuple[str, ...]
    latent_dim: int
    encoder: OneHotEncoder
    participant_map: np.ndarray
    candidate_map: np.ndarray
    candidate_utility: np.ndarray
    encoded_feature_names: tuple[str, ...]
    optimization_success: bool
    optimization_status: int
    optimization_message: str
    optimization_iterations: int
    training_objective: float

    def _encoded_profiles(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        participant = _as_profile_frame(
            participant_profiles, self.attributes, "participant"
        )
        alternative_a = _as_profile_frame(
            profile_a, self.attributes, "alternative a"
        )
        alternative_b = _as_profile_frame(
            profile_b, self.attributes, "alternative b"
        )
        _check_aligned(participant, alternative_a, alternative_b)
        return (
            self.encoder.transform(participant),
            self.encoder.transform(alternative_a),
            self.encoder.transform(alternative_b),
        )

    def decision_function(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> np.ndarray:
        """Return ideal-point utility(a) minus utility(b)."""
        participant, alternative_a, alternative_b = self._encoded_profiles(
            participant_profiles, profile_a, profile_b
        )
        return _scores_from_encoded(
            participant,
            alternative_a,
            alternative_b,
            self.participant_map,
            self.candidate_map,
            self.candidate_utility,
        )

    def predict_proba_a(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> np.ndarray:
        """Return the probability that alternative a is selected."""
        return expit(
            self.decision_function(participant_profiles, profile_a, profile_b)
        )

    def predict(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> np.ndarray:
        """Predict 1 for a, 0 for b, and -1 for an exact probability tie."""
        scores = self.decision_function(
            participant_profiles, profile_a, profile_b
        )
        return np.where(
            np.isclose(scores, 0.0, atol=1e-12, rtol=0.0),
            -1,
            (scores > 0.0).astype(int),
        )

    @property
    def parameter_count(self) -> int:
        return int(
            self.participant_map.size
            + self.candidate_map.size
            + self.candidate_utility.size
        )

    @property
    def reference_categories(self) -> dict[str, str | None]:
        references: dict[str, str | None] = {}
        for index, (attribute, categories) in enumerate(
            zip(self.attributes, self.encoder.categories_)
        ):
            drop_index = self.encoder.drop_idx_[index]
            references[attribute] = (
                None if drop_index is None else str(categories[int(drop_index)])
            )
        return references

    def participant_positions(
        self, participant_profiles: pd.DataFrame
    ) -> np.ndarray:
        """Map observed participant attributes to latent positions."""
        participant = _as_profile_frame(
            participant_profiles, self.attributes, "participant"
        )
        return self.encoder.transform(participant) @ self.participant_map

    def candidate_positions(self, profiles: pd.DataFrame) -> np.ndarray:
        """Map observed candidate attributes to latent positions."""
        candidate = _as_profile_frame(profiles, self.attributes, "candidate")
        return self.encoder.transform(candidate) @ self.candidate_map

    def save(self, path: str | Path) -> None:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, destination)

    @classmethod
    def load(cls, path: str | Path) -> "IdealPointPredictor":
        predictor = joblib.load(Path(path))
        if not isinstance(predictor, cls):
            raise TypeError(f"Serialized object is not {cls.__name__}")
        return predictor


@dataclass(frozen=True)
class IdealPointTrainer:
    """Fit a regularized linear attribute-informed ideal-point model."""

    attributes: tuple[str, ...]
    latent_dim: int = 2
    regularization_strength: float = 1e-3
    max_iter: int = 1000
    tolerance: float = 1e-8
    initialization_scale: float = 0.05
    random_state: int = 20260719

    def __post_init__(self) -> None:
        if not self.attributes:
            raise ValueError("At least one attribute is required")
        if len(set(self.attributes)) != len(self.attributes):
            raise ValueError("Attribute names must be unique")
        if self.latent_dim <= 0:
            raise ValueError("latent_dim must be positive")
        if self.regularization_strength < 0:
            raise ValueError("regularization_strength cannot be negative")
        if self.max_iter <= 0:
            raise ValueError("max_iter must be positive")
        if self.tolerance <= 0:
            raise ValueError("tolerance must be positive")
        if self.initialization_scale <= 0:
            raise ValueError("initialization_scale must be positive")

    def fit(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
        y: Sequence[int] | np.ndarray,
        category_profiles: pd.DataFrame | None = None,
    ) -> IdealPointPredictor:
        participant = _as_profile_frame(
            participant_profiles, self.attributes, "participant"
        )
        alternative_a = _as_profile_frame(
            profile_a, self.attributes, "alternative a"
        )
        alternative_b = _as_profile_frame(
            profile_b, self.attributes, "alternative b"
        )
        _check_aligned(participant, alternative_a, alternative_b)
        observed = np.asarray(y, dtype=float)
        if len(observed) != len(participant):
            raise ValueError("Training outcomes must align with profile rows")
        if not np.isin(observed, [0.0, 1.0]).all():
            raise ValueError("Training outcomes must contain only 0 and 1")
        if len(np.unique(observed)) != 2:
            raise ValueError("Training outcomes must contain both binary classes")

        all_training_profiles = pd.concat(
            [participant, alternative_a, alternative_b],
            ignore_index=True,
        )
        if category_profiles is not None:
            category_frame = _as_profile_frame(
                category_profiles, self.attributes, "category"
            )
            encoder_profiles = pd.concat(
                [category_frame, all_training_profiles], ignore_index=True
            )
        else:
            encoder_profiles = all_training_profiles
        encoder = OneHotEncoder(
            drop="first",
            handle_unknown="ignore",
            sparse_output=False,
            dtype=np.float64,
        )
        encoder.fit(encoder_profiles)
        participant_encoded = encoder.transform(participant)
        alternative_a_encoded = encoder.transform(alternative_a)
        alternative_b_encoded = encoder.transform(alternative_b)
        encoded_dim = participant_encoded.shape[1]
        if encoded_dim == 0:
            raise ValueError("At least one non-reference category is required")

        random = np.random.default_rng(self.random_state)
        participant_initial = random.normal(
            scale=self.initialization_scale,
            size=(encoded_dim, self.latent_dim),
        )
        candidate_initial = random.normal(
            scale=self.initialization_scale,
            size=(encoded_dim, self.latent_dim),
        )
        utility_initial = np.zeros(encoded_dim)
        initial = np.concatenate(
            [
                participant_initial.ravel(),
                candidate_initial.ravel(),
                utility_initial,
            ]
        )
        result = minimize(
            _objective_and_gradient,
            initial,
            args=(
                participant_encoded,
                alternative_a_encoded,
                alternative_b_encoded,
                observed,
                self.latent_dim,
                self.regularization_strength,
            ),
            method="L-BFGS-B",
            jac=True,
            bounds=[(-10.0, 10.0)] * len(initial),
            options={
                "maxiter": self.max_iter,
                "ftol": self.tolerance,
                "gtol": self.tolerance,
                "maxls": 50,
            },
        )
        if not np.isfinite(result.fun) or not np.isfinite(result.x).all():
            raise FloatingPointError("Ideal-point fit produced non-finite values")
        participant_map, candidate_map, candidate_utility = _unpack_parameters(
            result.x, encoded_dim, self.latent_dim
        )
        return IdealPointPredictor(
            attributes=self.attributes,
            latent_dim=self.latent_dim,
            encoder=encoder,
            participant_map=participant_map,
            candidate_map=candidate_map,
            candidate_utility=candidate_utility,
            encoded_feature_names=tuple(
                str(value)
                for value in encoder.get_feature_names_out(self.attributes)
            ),
            optimization_success=bool(result.success),
            optimization_status=int(result.status),
            optimization_message=str(result.message),
            optimization_iterations=int(result.nit),
            training_objective=float(result.fun),
        )
