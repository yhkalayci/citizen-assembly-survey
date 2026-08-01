"""Fast invariants for the clean paper-reproduction workflow."""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from ca_analysis.config import DATA_DIR
from ca_analysis.validation import validate
from models.common.data import load_scenario, respondent_split
from models.conditional_bt.model import ConditionalBradleyTerryTrainer
from models.metrics.weighted_l1.model import build_l1_design
from models.metrics.weighted_l2.model import build_l2_design


class ReleaseTests(unittest.TestCase):
    def test_public_inputs_pass_fail_closed_validation(self) -> None:
        self.assertEqual(validate()["status"], "passed")

    def test_shared_split_is_by_respondent(self) -> None:
        data = load_scenario(
            DATA_DIR / "comparisons.csv",
            "climate_with_party",
            task_scope="direct",
        )
        train, test = respondent_split(data, test_fraction=0.15, seed=20260719)
        self.assertFalse(
            set(data.respondent_ids[train]) & set(data.respondent_ids[test])
        )
        self.assertEqual(np.unique(data.respondent_ids[test]).size, 86)


class MetricTests(unittest.TestCase):
    def setUp(self) -> None:
        self.participant = pd.DataFrame(
            {"age_group": ["16-29", "16-29"], "gender": ["Female", "Female"]}
        )
        self.candidate_1 = pd.DataFrame(
            {"age_group": ["30-44", "45-60"], "gender": ["Female", "Male"]}
        )
        self.candidate_2 = pd.DataFrame(
            {"age_group": ["60+", "30-44"], "gender": ["Male", "Female"]}
        )

    def test_l2_changes_ordinal_gaps(self) -> None:
        design = build_l2_design(
            self.participant,
            self.candidate_1,
            self.candidate_2,
            ("age_group", "gender"),
        )
        np.testing.assert_allclose(
            design.candidate_1_distances,
            np.array([[1 / 9, 0.0], [4 / 9, 1.0]]),
        )

    def test_l1_and_l2_are_identical_for_nominal_attributes(self) -> None:
        l1 = build_l1_design(
            self.participant, self.candidate_1, self.candidate_2, ("gender",)
        )
        l2 = build_l2_design(
            self.participant, self.candidate_1, self.candidate_2, ("gender",)
        )
        np.testing.assert_array_equal(
            l1.candidate_1_distances, l2.candidate_1_distances
        )
        np.testing.assert_array_equal(
            l1.candidate_2_distances, l2.candidate_2_distances
        )


class ConditionalBradleyTerryTests(unittest.TestCase):
    def test_swapping_candidates_negates_scores(self) -> None:
        participant = pd.DataFrame({"color": ["red", "blue"] * 12})
        candidate_1 = pd.DataFrame({"color": ["red", "red"] * 12})
        candidate_2 = pd.DataFrame({"color": ["blue", "blue"] * 12})
        outcomes = np.array([1, 0] * 12)
        predictor = ConditionalBradleyTerryTrainer(("color",)).fit(
            participant, candidate_1, candidate_2, outcomes
        )
        forward = predictor.decision_function(
            participant, candidate_1, candidate_2
        )
        reverse = predictor.decision_function(
            participant, candidate_2, candidate_1
        )
        np.testing.assert_allclose(forward, -reverse, atol=1e-12)


if __name__ == "__main__":
    unittest.main()
