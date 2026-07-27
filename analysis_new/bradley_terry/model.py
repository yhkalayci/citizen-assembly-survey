"""Trainer and predictor for conditional categorical Bradley--Terry models.

For participant profile ``c`` and alternatives ``a`` and ``b``, the model uses

    logit P(a chosen | c) = beta' (x_a - x_b) + interactions(c, x_a - x_b).

The same one-hot encoder is used for all three profile roles.  There is no
ordinary intercept, so swapping the alternatives negates the score and makes
the two choice probabilities sum to one.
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


INTERACTION_MODES = ("main_effects", "same_attribute", "full")


def symmetric_accuracy(
    y: Sequence[int] | np.ndarray,
    scores: Sequence[float] | np.ndarray,
    tie_tolerance: float = 1e-12,
) -> tuple[float, np.ndarray]:
    """Return order-invariant accuracy and row-level correctness.

    A zero Bradley--Terry score means that the model assigns probability 0.5
    to both alternatives.  Such rows count as half-correct rather than being
    assigned to one side based on an arbitrary threshold convention.
    """
    observed = np.asarray(y, dtype=int)
    values = np.asarray(scores, dtype=float)
    if observed.ndim != 1 or values.ndim != 1 or len(observed) != len(values):
        raise ValueError("y and scores must be aligned one-dimensional arrays")
    if not np.isin(observed, [0, 1]).all():
        raise ValueError("y must contain only 0 and 1")
    ties = np.isclose(values, 0.0, atol=tie_tolerance, rtol=0.0)
    predicted = values > 0.0
    correct = (predicted == observed.astype(bool)).astype(float)
    correct[ties] = 0.5
    return float(correct.mean()), correct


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


@dataclass
class ConditionalBradleyTerryPredictor:
    """A fitted categorical Bradley--Terry predictor."""

    attributes: tuple[str, ...]
    interaction_mode: str
    encoder: OneHotEncoder
    classifier: LogisticRegression
    attribute_slices: dict[str, slice]
    encoded_feature_names: tuple[str, ...]
    design_feature_names: tuple[str, ...]

    def _design(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> np.ndarray:
        participants = _as_profile_frame(
            participant_profiles, self.attributes, "participant"
        )
        alternatives_a = _as_profile_frame(profile_a, self.attributes, "alternative a")
        alternatives_b = _as_profile_frame(profile_b, self.attributes, "alternative b")
        if not (len(participants) == len(alternatives_a) == len(alternatives_b)):
            raise ValueError("participant, alternative-a, and alternative-b rows must align")

        with np.errstate(all="ignore"):
            z_c = self.encoder.transform(participants)
            x_a = self.encoder.transform(alternatives_a)
            x_b = self.encoder.transform(alternatives_b)
            difference = x_a - x_b
            return _build_design(
                z_c,
                difference,
                self.attribute_slices,
                self.interaction_mode,
            )

    def decision_function(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> np.ndarray:
        """Return utility(a) minus utility(b) for each comparison."""
        with np.errstate(all="ignore"):
            return np.asarray(
                self.classifier.decision_function(
                    self._design(participant_profiles, profile_a, profile_b)
                ),
                dtype=float,
            )

    def predict_proba_a(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> np.ndarray:
        """Return the fitted probability that alternative a is selected."""
        design = self._design(participant_profiles, profile_a, profile_b)
        class_one = int(np.flatnonzero(self.classifier.classes_ == 1)[0])
        with np.errstate(all="ignore"):
            return self.classifier.predict_proba(design)[:, class_one]

    def predict(
        self,
        participant_profiles: pd.DataFrame,
        profile_a: pd.DataFrame,
        profile_b: pd.DataFrame,
    ) -> np.ndarray:
        """Predict 1 for a, 0 for b, and -1 for an exact probability tie."""
        scores = self.decision_function(participant_profiles, profile_a, profile_b)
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
        """Return symmetric accuracy, with exact probability ties worth 0.5."""
        scores = self.decision_function(participant_profiles, profile_a, profile_b)
        accuracy, _ = symmetric_accuracy(y, scores)
        return accuracy

    @property
    def coefficients(self) -> pd.Series:
        """Return fitted coefficients indexed by interpretable design names."""
        return pd.Series(
            self.classifier.coef_[0],
            index=self.design_feature_names,
            name="coefficient",
        )

    @property
    def reference_categories(self) -> dict[str, str | None]:
        """Return the dropped reference category for every profile attribute."""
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
    def load(cls, path: str | Path) -> "ConditionalBradleyTerryPredictor":
        """Load a predictor created by :meth:`save`."""
        predictor = joblib.load(Path(path))
        if not isinstance(predictor, cls):
            raise TypeError(f"Serialized object is not {cls.__name__}")
        return predictor


@dataclass(frozen=True)
class ConditionalBradleyTerryTrainer:
    """Fit an L2-regularized conditional Bradley--Terry model."""

    attributes: tuple[str, ...]
    interaction_mode: str = "same_attribute"
    regularization_c: float = 1.0
    max_iter: int = 5000
    tolerance: float = 1e-8

    def __post_init__(self) -> None:
        if not self.attributes:
            raise ValueError("At least one attribute is required")
        if len(set(self.attributes)) != len(self.attributes):
            raise ValueError("Attribute names must be unique")
        if self.interaction_mode not in INTERACTION_MODES:
            raise ValueError(
                f"interaction_mode must be one of {INTERACTION_MODES}"
            )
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
    ) -> ConditionalBradleyTerryPredictor:
        """Fit on aligned participant and alternative profile rows."""
        participant = _as_profile_frame(
            participant_profiles, self.attributes, "participant"
        )
        alternative_a = _as_profile_frame(profile_a, self.attributes, "alternative a")
        alternative_b = _as_profile_frame(profile_b, self.attributes, "alternative b")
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

        # Combining all three roles guarantees a common coordinate system for
        # participants and alternatives. An optional outcome-free category
        # frame can provide the experiment's complete, pre-specified levels.
        all_training_profiles = pd.concat(
            [participant, alternative_a, alternative_b],
            ignore_index=True,
        )
        if category_profiles is not None:
            category_frame = _as_profile_frame(
                category_profiles, self.attributes, "category"
            )
            encoder_profiles = pd.concat(
                [category_frame, all_training_profiles],
                ignore_index=True,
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
        attribute_slices = _attribute_slices(self.attributes, encoder)
        encoded_names = tuple(
            str(value) for value in encoder.get_feature_names_out(self.attributes)
        )
        design_names = _design_feature_names(
            encoded_names,
            attribute_slices,
            self.interaction_mode,
        )

        z_c = encoder.transform(participant)
        difference = encoder.transform(alternative_a) - encoder.transform(alternative_b)
        design = _build_design(
            z_c,
            difference,
            attribute_slices,
            self.interaction_mode,
        )
        classifier = LogisticRegression(
            fit_intercept=False,
            penalty="l2",
            C=self.regularization_c,
            solver="lbfgs",
            max_iter=self.max_iter,
            tol=self.tolerance,
        )
        # Some macOS Accelerate/NumPy builds leave floating-point status flags
        # set during L-BFGS matrix products even when the fitted values remain
        # finite. Suppress those low-level warnings, then validate the result.
        with np.errstate(all="ignore"):
            classifier.fit(design, observed)
        if not np.isfinite(classifier.coef_).all():
            raise FloatingPointError("Bradley--Terry fit produced non-finite coefficients")
        return ConditionalBradleyTerryPredictor(
            attributes=self.attributes,
            interaction_mode=self.interaction_mode,
            encoder=encoder,
            classifier=classifier,
            attribute_slices=attribute_slices,
            encoded_feature_names=encoded_names,
            design_feature_names=design_names,
        )


def _attribute_slices(
    attributes: tuple[str, ...],
    encoder: OneHotEncoder,
) -> dict[str, slice]:
    result: dict[str, slice] = {}
    start = 0
    for index, (attribute, categories) in enumerate(
        zip(attributes, encoder.categories_)
    ):
        dropped = 0 if encoder.drop_idx_[index] is None else 1
        width = len(categories) - dropped
        result[attribute] = slice(start, start + width)
        start += width
    return result


def _build_design(
    participant_encoded: np.ndarray,
    alternative_difference: np.ndarray,
    attribute_slices: dict[str, slice],
    interaction_mode: str,
) -> np.ndarray:
    blocks = [alternative_difference]
    if interaction_mode == "main_effects":
        return alternative_difference
    if interaction_mode == "full":
        interactions = np.einsum(
            "ni,nj->nij",
            participant_encoded,
            alternative_difference,
        ).reshape(len(alternative_difference), -1)
        return np.concatenate([alternative_difference, interactions], axis=1)
    if interaction_mode != "same_attribute":
        raise ValueError(f"Unknown interaction mode: {interaction_mode}")
    for attribute_slice in attribute_slices.values():
        participant_block = participant_encoded[:, attribute_slice]
        difference_block = alternative_difference[:, attribute_slice]
        interactions = np.einsum(
            "ni,nj->nij",
            participant_block,
            difference_block,
        ).reshape(len(alternative_difference), -1)
        if interactions.shape[1]:
            blocks.append(interactions)
    return np.concatenate(blocks, axis=1)


def _design_feature_names(
    encoded_names: tuple[str, ...],
    attribute_slices: dict[str, slice],
    interaction_mode: str,
) -> tuple[str, ...]:
    main_names = [f"alternative::{name}" for name in encoded_names]
    if interaction_mode == "main_effects":
        return tuple(main_names)
    names = list(main_names)
    if interaction_mode == "full":
        for participant_name in encoded_names:
            for alternative_name in encoded_names:
                names.append(
                    f"participant::{participant_name}"
                    f"*alternative::{alternative_name}"
                )
        return tuple(names)
    for attribute, attribute_slice in attribute_slices.items():
        block_names = encoded_names[attribute_slice]
        for participant_name in block_names:
            for alternative_name in block_names:
                names.append(
                    f"participant::{participant_name}"
                    f"*alternative::{alternative_name}"
                    f"[{attribute}]"
                )
    return tuple(names)
