"""Invariants for regular BT on participant-subtracted profiles."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve()
BRADLEY_TERRY_DIR = HERE.parents[2]
ANALYSIS_DIR = BRADLEY_TERRY_DIR.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.model import ConditionalBradleyTerryTrainer  # noqa: E402
from bradley_terry.subtracted_profile_bt.model import (  # noqa: E402
    SubtractedProfileBTPredictor,
    SubtractedProfileBTTrainer,
)


class SubtractedProfileBTTests(unittest.TestCase):
    @staticmethod
    def _profiles():
        participant = pd.DataFrame(
            {
                "color": ["red", "blue", "green", "red"] * 8,
                "shape": ["round", "square", "round", "square"] * 8,
            }
        )
        alternative_a = pd.DataFrame(
            {
                "color": ["red", "green", "blue", "blue"] * 8,
                "shape": ["round", "round", "square", "round"] * 8,
            }
        )
        alternative_b = pd.DataFrame(
            {
                "color": ["blue", "blue", "green", "red"] * 8,
                "shape": ["square", "square", "round", "square"] * 8,
            }
        )
        y = np.array([1, 0, 1, 0] * 8)
        return participant, alternative_a, alternative_b, y

    def test_relative_profiles_are_computed_before_bt_difference(self):
        participant, alternative_a, alternative_b, y = self._profiles()
        predictor = SubtractedProfileBTTrainer(
            attributes=("color", "shape")
        ).fit(participant, alternative_a, alternative_b, y)
        relative_a, relative_b = predictor.relative_profiles(
            participant, alternative_a, alternative_b
        )
        encoded_p = predictor.encoder.transform(participant)
        encoded_a = predictor.encoder.transform(alternative_a)
        encoded_b = predictor.encoder.transform(alternative_b)
        np.testing.assert_array_equal(relative_a, encoded_a - encoded_p)
        np.testing.assert_array_equal(relative_b, encoded_b - encoded_p)
        np.testing.assert_array_equal(
            predictor.design_matrix(participant, alternative_a, alternative_b),
            encoded_a - encoded_b,
        )

    def test_scores_equal_main_effects_bt(self):
        participant, alternative_a, alternative_b, y = self._profiles()
        relative = SubtractedProfileBTTrainer(
            attributes=("color", "shape")
        ).fit(participant, alternative_a, alternative_b, y)
        main_effects = ConditionalBradleyTerryTrainer(
            attributes=("color", "shape"),
            interaction_mode="main_effects",
        ).fit(participant, alternative_a, alternative_b, y)
        np.testing.assert_allclose(
            relative.decision_function(
                participant, alternative_a, alternative_b
            ),
            main_effects.decision_function(
                participant, alternative_a, alternative_b
            ),
            atol=1e-12,
        )
        np.testing.assert_allclose(
            relative.classifier.coef_,
            main_effects.classifier.coef_,
            atol=1e-12,
        )

    def test_changing_participant_does_not_change_linear_bt_score(self):
        participant, alternative_a, alternative_b, y = self._profiles()
        predictor = SubtractedProfileBTTrainer(
            attributes=("color", "shape")
        ).fit(participant, alternative_a, alternative_b, y)
        changed = participant.iloc[::-1].reset_index(drop=True)
        np.testing.assert_allclose(
            predictor.decision_function(
                participant, alternative_a, alternative_b
            ),
            predictor.decision_function(
                changed, alternative_a, alternative_b
            ),
            atol=1e-12,
        )

    def test_swap_symmetry_and_serialization(self):
        participant, alternative_a, alternative_b, y = self._profiles()
        predictor = SubtractedProfileBTTrainer(
            attributes=("color", "shape")
        ).fit(participant, alternative_a, alternative_b, y)
        forward = predictor.decision_function(
            participant, alternative_a, alternative_b
        )
        reverse = predictor.decision_function(
            participant, alternative_b, alternative_a
        )
        np.testing.assert_allclose(forward, -reverse, atol=1e-12)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.joblib"
            predictor.save(path)
            restored = SubtractedProfileBTPredictor.load(path)
            np.testing.assert_allclose(
                forward,
                restored.decision_function(
                    participant, alternative_a, alternative_b
                ),
            )


if __name__ == "__main__":
    unittest.main()
