"""Fast invariants for the conditional Bradley--Terry trainer and predictor."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve()
BRADLEY_TERRY_DIR = HERE.parents[1]
ANALYSIS_DIR = BRADLEY_TERRY_DIR.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.data import load_scenario, respondent_split  # noqa: E402
from bradley_terry.model import (  # noqa: E402
    ConditionalBradleyTerryPredictor,
    ConditionalBradleyTerryTrainer,
)
from bradley_terry.run_full_tuned import participant_subset_split  # noqa: E402


class BradleyTerryTests(unittest.TestCase):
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

    def test_swapping_alternatives_negates_scores_and_probabilities(self):
        participant, alternative_a, alternative_b, y = self._synthetic_profiles()
        predictor = ConditionalBradleyTerryTrainer(
            attributes=("color", "shape"),
        ).fit(participant, alternative_a, alternative_b, y)
        forward_score = predictor.decision_function(
            participant, alternative_a, alternative_b
        )
        reverse_score = predictor.decision_function(
            participant, alternative_b, alternative_a
        )
        forward_probability = predictor.predict_proba_a(
            participant, alternative_a, alternative_b
        )
        reverse_probability = predictor.predict_proba_a(
            participant, alternative_b, alternative_a
        )
        np.testing.assert_allclose(forward_score, -reverse_score, atol=1e-12)
        np.testing.assert_allclose(
            forward_probability + reverse_probability,
            np.ones(len(y)),
            atol=1e-12,
        )
        np.testing.assert_allclose(predictor.classifier.intercept_, [0.0])

    def test_design_sizes_match_model_hierarchy(self):
        participant, alternative_a, alternative_b, y = self._synthetic_profiles()
        expected = {
            "main_effects": 3,
            "same_attribute": 8,
            "full": 12,
        }
        for mode, parameter_count in expected.items():
            with self.subTest(mode=mode):
                predictor = ConditionalBradleyTerryTrainer(
                    attributes=("color", "shape"),
                    interaction_mode=mode,
                ).fit(participant, alternative_a, alternative_b, y)
                self.assertEqual(
                    len(predictor.design_feature_names),
                    parameter_count,
                )

    def test_predictor_round_trip(self):
        participant, alternative_a, alternative_b, y = self._synthetic_profiles()
        predictor = ConditionalBradleyTerryTrainer(
            attributes=("color", "shape"),
        ).fit(participant, alternative_a, alternative_b, y)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "predictor.joblib"
            predictor.save(path)
            restored = ConditionalBradleyTerryPredictor.load(path)
            np.testing.assert_allclose(
                predictor.predict_proba_a(
                    participant, alternative_a, alternative_b
                ),
                restored.predict_proba_a(
                    participant, alternative_a, alternative_b
                ),
            )

    def test_real_scenario_split_is_by_respondent_and_uses_full_contract(self):
        data_path = ANALYSIS_DIR / "data" / "comparisons.csv"
        general = load_scenario(data_path, "general", task_scope="direct")
        climate = load_scenario(data_path, "climate", task_scope="direct")
        joint = load_scenario(data_path, "climate_with_party", task_scope="direct")
        self.assertEqual(len(general.attributes), 8)
        self.assertEqual(len(climate.attributes), 8)
        self.assertEqual(len(joint.attributes), 9)
        self.assertIn("political_alignment", general.attributes)
        self.assertNotIn("climate_concern", general.attributes)
        self.assertIn("climate_concern", climate.attributes)
        self.assertNotIn("political_alignment", climate.attributes)
        self.assertIn("political_alignment", joint.attributes)
        self.assertIn("climate_concern", joint.attributes)

        train, test = respondent_split(joint, test_fraction=0.15, seed=20260719)
        self.assertFalse(
            set(joint.respondent_ids[train]) & set(joint.respondent_ids[test])
        )
        self.assertTrue(np.all(train ^ test))
        self.assertEqual(np.unique(joint.respondent_ids[test]).size, 86)

    def test_nested_regularization_split_uses_only_outer_train_participants(self):
        data_path = ANALYSIS_DIR / "data" / "comparisons.csv"
        data = load_scenario(
            data_path,
            "climate_with_party",
            task_scope="direct",
        )
        outer_train, outer_test = respondent_split(
            data,
            test_fraction=0.15,
            seed=20260719,
        )
        inner_fit, inner_validation = participant_subset_split(
            data,
            outer_train,
            validation_fraction=0.20,
            seed=20270719,
        )
        fit_ids = set(data.respondent_ids[inner_fit])
        validation_ids = set(data.respondent_ids[inner_validation])
        test_ids = set(data.respondent_ids[outer_test])

        self.assertFalse(fit_ids & validation_ids)
        self.assertFalse(fit_ids & test_ids)
        self.assertFalse(validation_ids & test_ids)
        self.assertTrue(np.all((inner_fit | inner_validation) == outer_train))
        self.assertFalse(np.any((inner_fit | inner_validation) & outer_test))

    def test_ranking_storage_order_is_randomized_in_all_scope(self):
        data_path = ANALYSIS_DIR / "data" / "comparisons.csv"
        general = load_scenario(data_path, "general", task_scope="all")
        ranking = general.task_types == "ranking"
        candidate1_share = float(general.y[ranking].mean())
        self.assertGreater(candidate1_share, 0.48)
        self.assertLess(candidate1_share, 0.52)


if __name__ == "__main__":
    unittest.main()
