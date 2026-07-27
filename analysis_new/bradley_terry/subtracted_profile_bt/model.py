"""Regular Bradley--Terry scoring of participant-subtracted profiles.

For participant profile ``p`` and candidate profiles ``a`` and ``b``, define

    r_pa = x_a - z_p
    r_pb = x_b - z_p

and fit the regular feature-based Bradley--Terry model

    logit P(a chosen) = theta' (r_pa - r_pb).

With a linear score, ``r_pa - r_pb = x_a - x_b`` exactly.  The implementation
keeps the two relative profiles explicit so that this cancellation is tested
and documented rather than assumed.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import OneHotEncoder

from bradley_terry.model import symmetric_accuracy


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


@dataclass
class SubtractedProfileBTPredictor:
    """Fitted regular BT predictor using participant-subtracted profiles."""

    attributes: tuple[str, ...]
    encoder: OneHotEncoder
    classifier: LogisticRegression
    encoded_feature_names: tuple[str, ...]

    def relative_profiles(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Return ``x_a-z_p`` and ``x_b-z_p`` in the shared encoded space."""
        participant = _profile_frame(
            participant_profiles, self.attributes, "participant"
        )
        alternative_a = _profile_frame(
            profile_a, self.attributes, "alternative a"
        )
        alternative_b = _profile_frame(
            profile_b, self.attributes, "alternative b"
        )
        if not (len(participant) == len(alternative_a) == len(alternative_b)):
            raise ValueError(
                "participant, alternative-a, and alternative-b rows must align"
            )
        with np.errstate(all="ignore"):
            encoded_participant = self.encoder.transform(participant)
            encoded_a = self.encoder.transform(alternative_a)
            encoded_b = self.encoder.transform(alternative_b)
        return (
            encoded_a - encoded_participant,
            encoded_b - encoded_participant,
        )

    def design_matrix(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> np.ndarray:
        """Return the regular BT comparison ``(x_a-z_p)-(x_b-z_p)``."""
        relative_a, relative_b = self.relative_profiles(
            participant_profiles, profile_a, profile_b
        )
        return relative_a - relative_b

    def decision_function(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> np.ndarray:
        """Return regular BT utility of ``a-p`` minus utility of ``b-p``."""
        design = self.design_matrix(
            participant_profiles, profile_a, profile_b
        )
        with np.errstate(all="ignore"):
            return np.asarray(
                self.classifier.decision_function(design),
                dtype=float,
            )

    def predict_proba_a(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> np.ndarray:
        """Return the probability that candidate a is chosen."""
        design = self.design_matrix(
            participant_profiles, profile_a, profile_b
        )
        class_one = int(np.flatnonzero(self.classifier.classes_ == 1)[0])
        with np.errstate(all="ignore"):
            return self.classifier.predict_proba(design)[:, class_one]

    def predict(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> np.ndarray:
        """Predict 1 for a, 0 for b, and -1 for an exact tie."""
        scores = self.decision_function(
            participant_profiles, profile_a, profile_b
        )
        return np.where(
            np.isclose(scores, 0.0, atol=1e-12, rtol=0.0),
            -1,
            (scores > 0.0).astype(int),
        )

    def score(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
        y: Sequence[int] | np.ndarray,
    ) -> float:
        """Return symmetric accuracy, counting exact ties as half-correct."""
        scores = self.decision_function(
            participant_profiles, profile_a, profile_b
        )
        accuracy, _ = symmetric_accuracy(y, scores)
        return accuracy

    @property
    def coefficients(self) -> pd.Series:
        """Return regular BT coefficients indexed by encoded profile feature."""
        return pd.Series(
            self.classifier.coef_[0],
            index=(
                f"relative_profile::{name}"
                for name in self.encoded_feature_names
            ),
            name="coefficient",
        )

    @property
    def reference_categories(self) -> dict[str, str | None]:
        """Return the dropped reference category for every attribute."""
        references: dict[str, str | None] = {}
        for index, (attribute, categories) in enumerate(
            zip(self.attributes, self.encoder.categories_)
        ):
            drop_index = self.encoder.drop_idx_[index]
            references[attribute] = (
                None if drop_index is None else str(categories[int(drop_index)])
            )
        return references

    def save(self, path: str | Path) -> None:
        """Serialize the fitted encoder and classifier."""
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, destination)

    @classmethod
    def load(cls, path: str | Path) -> "SubtractedProfileBTPredictor":
        """Load a predictor created by :meth:`save`."""
        predictor = joblib.load(Path(path))
        if not isinstance(predictor, cls):
            raise TypeError(f"Serialized object is not {cls.__name__}")
        return predictor


@dataclass(frozen=True)
class SubtractedProfileBTTrainer:
    """Fit regular L2 Bradley--Terry on participant-subtracted profiles."""

    attributes: tuple[str, ...]
    regularization_c: float = 1.0
    max_iter: int = 5000
    tolerance: float = 1e-8

    def __post_init__(self) -> None:
        if not self.attributes:
            raise ValueError("At least one attribute is required")
        if len(set(self.attributes)) != len(self.attributes):
            raise ValueError("Attribute names must be unique")
        if self.regularization_c <= 0:
            raise ValueError("regularization_c must be positive")
        if self.max_iter <= 0:
            raise ValueError("max_iter must be positive")

    def fit(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
        y: Sequence[int] | np.ndarray,
        category_profiles: pd.DataFrame | None = None,
    ) -> SubtractedProfileBTPredictor:
        """Encode profiles, subtract the participant, and fit regular BT."""
        participant = _profile_frame(
            participant_profiles, self.attributes, "participant"
        )
        alternative_a = _profile_frame(
            profile_a, self.attributes, "alternative a"
        )
        alternative_b = _profile_frame(
            profile_b, self.attributes, "alternative b"
        )
        observed = np.asarray(y, dtype=int)
        if not (
            len(participant)
            == len(alternative_a)
            == len(alternative_b)
            == len(observed)
        ):
            raise ValueError("All training inputs must contain the same number of rows")
        if not np.isin(observed, [0, 1]).all() or len(np.unique(observed)) != 2:
            raise ValueError("Training outcomes must contain both binary classes")

        profiles = pd.concat(
            [participant, alternative_a, alternative_b],
            ignore_index=True,
        )
        if category_profiles is not None:
            categories = _profile_frame(
                category_profiles, self.attributes, "category"
            )
            profiles = pd.concat([categories, profiles], ignore_index=True)
        encoder = OneHotEncoder(
            drop="first",
            handle_unknown="ignore",
            sparse_output=False,
            dtype=np.float64,
        )
        encoder.fit(profiles)
        encoded_names = tuple(
            str(name)
            for name in encoder.get_feature_names_out(self.attributes)
        )
        encoded_participant = encoder.transform(participant)
        encoded_a = encoder.transform(alternative_a)
        encoded_b = encoder.transform(alternative_b)
        relative_a = encoded_a - encoded_participant
        relative_b = encoded_b - encoded_participant
        design = relative_a - relative_b
        if not np.array_equal(design, encoded_a - encoded_b):
            raise RuntimeError("Participant subtraction did not cancel as expected")

        classifier = LogisticRegression(
            fit_intercept=False,
            penalty="l2",
            C=self.regularization_c,
            solver="lbfgs",
            max_iter=self.max_iter,
            tol=self.tolerance,
        )
        with np.errstate(all="ignore"):
            classifier.fit(design, observed)
        if not np.isfinite(classifier.coef_).all():
            raise FloatingPointError(
                "Subtracted-profile BT fit produced non-finite coefficients"
            )
        return SubtractedProfileBTPredictor(
            attributes=self.attributes,
            encoder=encoder,
            classifier=classifier,
            encoded_feature_names=encoded_names,
        )
