"""Fast invariants for the ideal-point trainer and predictor."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import check_grad


HERE = Path(__file__).resolve()
IDEAL_POINT_DIR = HERE.parents[1]
BRADLEY_TERRY_DIR = IDEAL_POINT_DIR.parent
ANALYSIS_DIR = BRADLEY_TERRY_DIR.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.data import load_scenario, respondent_split  # noqa: E402
from bradley_terry.ideal_point.model import (  # noqa: E402
    IdealPointPredictor,
    IdealPointTrainer,
    _objective_and_gradient,
)
from bradley_terry.ideal_point.run import expected_calibration_error  # noqa: E402


class IdealPointTests(unittest.TestCase):
    @staticmethod
    def _synthetic_profiles():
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

    def test_analytic_gradient(self):
        random = np.random.default_rng(7)
        participant = random.normal(size=(9, 3))
        a = random.normal(size=(9, 3))
        b = random.normal(size=(9, 3))
        y = random.integers(0, 2, size=9).astype(float)
        parameters = random.normal(scale=0.2, size=15)

        def objective(values):
            return _objective_and_gradient(
                values, participant, a, b, y, 2, 0.01
            )[0]

        def gradient(values):
            return _objective_and_gradient(
                values, participant, a, b, y, 2, 0.01
            )[1]

        self.assertLess(check_grad(objective, gradient, parameters), 1e-5)

    def test_swapping_alternatives_negates_score(self):
        participant, alternative_a, alternative_b, y = self._synthetic_profiles()
        predictor = IdealPointTrainer(
            attributes=("color", "shape"),
            latent_dim=2,
            max_iter=300,
            random_state=3,
        ).fit(participant, alternative_a, alternative_b, y)
        forward = predictor.decision_function(
            participant, alternative_a, alternative_b
        )
        reverse = predictor.decision_function(
            participant, alternative_b, alternative_a
        )
        np.testing.assert_allclose(forward, -reverse, atol=1e-10)
        np.testing.assert_allclose(
            predictor.predict_proba_a(
                participant, alternative_a, alternative_b
            )
            + predictor.predict_proba_a(
                participant, alternative_b, alternative_a
            ),
            np.ones(len(y)),
            atol=1e-10,
        )

    def test_positions_depend_on_attributes_not_respondent_ids(self):
        participant, alternative_a, alternative_b, y = self._synthetic_profiles()
        predictor = IdealPointTrainer(
            attributes=("color", "shape"),
            random_state=4,
        ).fit(participant, alternative_a, alternative_b, y)
        duplicate_profiles = pd.DataFrame(
            {"color": ["red", "red"], "shape": ["round", "round"]}
        )
        positions = predictor.participant_positions(duplicate_profiles)
        np.testing.assert_allclose(positions[0], positions[1])
        self.assertEqual(
            set(predictor.encoder.feature_names_in_), {"color", "shape"}
        )

    def test_serialization_round_trip(self):
        participant, alternative_a, alternative_b, y = self._synthetic_profiles()
        predictor = IdealPointTrainer(
            attributes=("color", "shape"),
            random_state=5,
        ).fit(participant, alternative_a, alternative_b, y)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ideal_point.joblib"
            predictor.save(path)
            restored = IdealPointPredictor.load(path)
            np.testing.assert_allclose(
                predictor.predict_proba_a(
                    participant, alternative_a, alternative_b
                ),
                restored.predict_proba_a(
                    participant, alternative_a, alternative_b
                ),
            )

    def test_ece_known_cases(self):
        y = np.array([0, 1, 0, 1])
        perfectly_calibrated = np.array([0.0, 1.0, 0.0, 1.0])
        self.assertAlmostEqual(
            expected_calibration_error(y, perfectly_calibrated), 0.0
        )
        uninformative = np.full(4, 0.5)
        self.assertAlmostEqual(
            expected_calibration_error(y, uninformative), 0.0
        )

    def test_primary_split_contract(self):
        data = load_scenario(
            ANALYSIS_DIR / "data" / "comparisons.csv",
            "climate_with_party",
            task_scope="direct",
        )
        train, test = respondent_split(data, test_fraction=0.15, seed=20260719)
        self.assertEqual(len(data.attributes), 9)
        self.assertFalse(
            set(data.respondent_ids[train]) & set(data.respondent_ids[test])
        )
        self.assertEqual(np.unique(data.respondent_ids[test]).size, 86)


if __name__ == "__main__":
    unittest.main()
