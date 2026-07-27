"""Invariants for the backup large-margin weighted-L1 model."""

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

from bradley_terry.large_margin_l1.model import (  # noqa: E402
    LargeMarginL1Design,
    attribute_distances,
    build_l1_design,
    fit_large_margin_l1,
)


class LargeMarginL1Tests(unittest.TestCase):
    def test_attribute_distances_preserve_ordinal_gap_and_nominal_mismatch(self):
        participant = pd.DataFrame(
            {
                "age_group": ["16-29", "16-29"],
                "gender": ["Female", "Female"],
            }
        )
        candidate = pd.DataFrame(
            {
                "age_group": ["30-44", "60+"],
                "gender": ["Female", "Male"],
            }
        )
        observed = attribute_distances(
            participant,
            candidate,
            ("age_group", "gender"),
        )
        np.testing.assert_allclose(
            observed,
            np.array([[1 / 3, 0.0], [1.0, 1.0]]),
        )

    def test_one_dimensional_solution_matches_closed_form(self):
        design = LargeMarginL1Design(
            attributes=("feature",),
            candidate_1_distances=np.zeros((8, 1)),
            candidate_2_distances=np.ones((8, 1)),
        )
        outcomes = np.ones(8, dtype=int)
        predictor = fit_large_margin_l1(
            design,
            outcomes,
            regularization_strength=2.0,
            margin=1.0,
        )
        self.assertAlmostEqual(predictor.weights[0], 0.5, places=5)
        self.assertTrue(predictor.converged)

    def test_swapping_candidates_negates_metric_score(self):
        participant = pd.DataFrame(
            {
                "age_group": ["16-29", "60+"] * 8,
                "gender": ["Female", "Male"] * 8,
            }
        )
        candidate_1 = pd.DataFrame(
            {
                "age_group": ["16-29", "45-60"] * 8,
                "gender": ["Female", "Female"] * 8,
            }
        )
        candidate_2 = pd.DataFrame(
            {
                "age_group": ["60+", "60+"] * 8,
                "gender": ["Male", "Male"] * 8,
            }
        )
        outcomes = np.array([1, 0] * 8)
        forward = build_l1_design(
            participant,
            candidate_1,
            candidate_2,
            ("age_group", "gender"),
        )
        reverse = build_l1_design(
            participant,
            candidate_2,
            candidate_1,
            ("age_group", "gender"),
        )
        predictor = fit_large_margin_l1(forward, outcomes)
        np.testing.assert_allclose(
            predictor.decision_function(forward),
            -predictor.decision_function(reverse),
            atol=1e-12,
        )
        self.assertTrue(np.all(predictor.weights >= 0))
        self.assertGreater(predictor.confidence_scale, 0)


if __name__ == "__main__":
    unittest.main()
