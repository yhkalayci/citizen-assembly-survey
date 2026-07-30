"""Invariants for the large-margin weighted-L2 model."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve()
BRADLEY_TERRY_DIR = HERE.parents[2]
ANALYSIS_DIR = BRADLEY_TERRY_DIR.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.large_margin_l1.model import build_l1_design  # noqa: E402
from bradley_terry.large_margin_l2.model import (  # noqa: E402
    build_l2_design,
    fit_large_margin_l2,
)


class LargeMarginL2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.participant = pd.DataFrame(
            {
                "age_group": ["16-29", "16-29"],
                "gender": ["Female", "Female"],
            }
        )
        self.candidate_1 = pd.DataFrame(
            {
                "age_group": ["30-44", "45-60"],
                "gender": ["Female", "Male"],
            }
        )
        self.candidate_2 = pd.DataFrame(
            {
                "age_group": ["60+", "30-44"],
                "gender": ["Male", "Female"],
            }
        )
        self.attributes = ("age_group", "gender")

    def test_l2_squares_ordinal_gaps_but_not_binary_mismatches(self):
        design = build_l2_design(
            self.participant,
            self.candidate_1,
            self.candidate_2,
            self.attributes,
        )
        np.testing.assert_allclose(
            design.candidate_1_distances,
            np.array([[1 / 9, 0.0], [4 / 9, 1.0]]),
        )
        np.testing.assert_allclose(
            design.candidate_2_distances,
            np.array([[1.0, 1.0], [1 / 9, 0.0]]),
        )

    def test_l1_and_l2_are_identical_for_categorical_distances(self):
        categorical = ("gender",)
        l1 = build_l1_design(
            self.participant,
            self.candidate_1,
            self.candidate_2,
            categorical,
        )
        l2 = build_l2_design(
            self.participant,
            self.candidate_1,
            self.candidate_2,
            categorical,
        )
        np.testing.assert_array_equal(
            l1.candidate_1_distances,
            l2.candidate_1_distances,
        )
        np.testing.assert_array_equal(
            l1.candidate_2_distances,
            l2.candidate_2_distances,
        )

    def test_swapping_candidates_negates_l2_score(self):
        participant = pd.concat([self.participant] * 8, ignore_index=True)
        candidate_1 = pd.concat([self.candidate_1] * 8, ignore_index=True)
        candidate_2 = pd.concat([self.candidate_2] * 8, ignore_index=True)
        outcomes = np.array([1, 0] * 8)
        forward = build_l2_design(
            participant,
            candidate_1,
            candidate_2,
            self.attributes,
        )
        reverse = build_l2_design(
            participant,
            candidate_2,
            candidate_1,
            self.attributes,
        )
        predictor = fit_large_margin_l2(forward, outcomes)
        np.testing.assert_allclose(
            predictor.decision_function(forward),
            -predictor.decision_function(reverse),
            atol=1e-12,
        )
        self.assertTrue(np.all(predictor.weights >= 0))
        self.assertGreater(predictor.confidence_scale, 0)


if __name__ == "__main__":
    unittest.main()
