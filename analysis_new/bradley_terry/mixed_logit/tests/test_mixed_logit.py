"""Fast invariants for mixed-logit estimation and prediction."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve()
ANALYSIS_DIR = HERE.parents[3]
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.mixed_logit.model import (  # noqa: E402
    MixedLogitPredictor,
    MixedLogitTrainer,
)
from bradley_terry.mixed_logit.run import expected_calibration_error  # noqa: E402


class MixedLogitTests(unittest.TestCase):
    @staticmethod
    def _synthetic_profiles():
        repetitions = 8
        participant = pd.DataFrame(
            {
                "age_group": ["young", "old", "young", "old"] * repetitions,
                "gender": ["f", "m", "f", "m"] * repetitions,
                "region": ["north", "south", "south", "north"] * repetitions,
            }
        )
        alternative_a = pd.DataFrame(
            {
                "age_group": ["young", "young", "old", "old"] * repetitions,
                "gender": ["f", "f", "m", "m"] * repetitions,
                "region": ["north", "north", "south", "south"] * repetitions,
            }
        )
        alternative_b = pd.DataFrame(
            {
                "age_group": ["old", "old", "young", "young"] * repetitions,
                "gender": ["m", "m", "f", "f"] * repetitions,
                "region": ["south", "south", "north", "north"] * repetitions,
            }
        )
        y = np.array([1, 0, 1, 0] * repetitions)
        ids = np.repeat([f"r{index}" for index in range(8)], 4)
        return participant, alternative_a, alternative_b, y, ids

    def _fit(self):
        participant, alternative_a, alternative_b, y, ids = (
            self._synthetic_profiles()
        )
        predictor, diagnostics = MixedLogitTrainer(
            attributes=("age_group", "gender", "region"),
            em_iterations=2,
            optimizer_max_iter=100,
        ).fit(
            participant,
            alternative_a,
            alternative_b,
            y,
            respondent_ids=ids,
        )
        return predictor, diagnostics, (
            participant,
            alternative_a,
            alternative_b,
            y,
            ids,
        )

    def test_population_prediction_is_antisymmetric(self):
        predictor, _, values = self._fit()
        participant, alternative_a, alternative_b, _, _ = values
        forward = predictor.predict_proba_a(
            participant, alternative_a, alternative_b
        )
        reverse = predictor.predict_proba_a(
            participant, alternative_b, alternative_a
        )
        np.testing.assert_allclose(forward + reverse, 1.0, atol=1e-12)

    def test_conditional_modes_require_known_training_respondents(self):
        predictor, diagnostics, values = self._fit()
        participant, alternative_a, alternative_b, _, ids = values
        conditional = predictor.predict_proba_a(
            participant,
            alternative_a,
            alternative_b,
            respondent_ids=ids,
            conditional=True,
        )
        self.assertTrue(np.isfinite(conditional).all())
        self.assertEqual(diagnostics["random_slope_count"], 3)
        with self.assertRaises(ValueError):
            predictor.predict_proba_a(
                participant.iloc[:1],
                alternative_a.iloc[:1],
                alternative_b.iloc[:1],
                respondent_ids=["held_out_person"],
                conditional=True,
            )

    def test_predictor_round_trip(self):
        predictor, _, values = self._fit()
        participant, alternative_a, alternative_b, _, _ = values
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mixed.joblib"
            predictor.save(path)
            restored = MixedLogitPredictor.load(path)
            np.testing.assert_allclose(
                predictor.predict_proba_a(
                    participant, alternative_a, alternative_b
                ),
                restored.predict_proba_a(
                    participant, alternative_a, alternative_b
                ),
            )

    def test_ece_fixed_bins(self):
        observed = np.array([0, 0, 1, 1])
        perfect = np.array([0.0, 0.0, 1.0, 1.0])
        self.assertAlmostEqual(
            expected_calibration_error(observed, perfect, bins=10),
            0.0,
        )


if __name__ == "__main__":
    unittest.main()
