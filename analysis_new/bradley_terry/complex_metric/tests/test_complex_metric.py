"""Invariants for complex metric representations."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve()
ANALYSIS_DIR = HERE.parents[3]
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.complex_metric.model import (  # noqa: E402
    build_category_metric_design,
    build_compact_category_cross_design,
    build_cubic_category_cross_design,
    build_category_cross_design,
    build_quadratic_profile_design,
    fit_metric,
)


class ComplexMetricTests(unittest.TestCase):
    def setUp(self):
        self.attributes = ("gender", "age_group")
        self.participant = pd.DataFrame(
            {
                "gender": ["F", "M", "F", "M"],
                "age_group": ["16-29", "30-44", "45-60", "60+"],
            }
        )
        self.a = pd.DataFrame(
            {
                "gender": ["F", "F", "M", "M"],
                "age_group": ["30-44", "30-44", "60+", "16-29"],
            }
        )
        self.b = pd.DataFrame(
            {
                "gender": ["M", "M", "F", "F"],
                "age_group": ["45-60", "16-29", "45-60", "60+"],
            }
        )
        self.categories = pd.concat(
            [self.participant, self.a, self.b], ignore_index=True
        )

    def test_swapping_candidates_negates_every_design(self):
        for builder in (
            build_quadratic_profile_design,
            build_category_metric_design,
            build_compact_category_cross_design,
            build_cubic_category_cross_design,
            build_category_cross_design,
        ):
            original = builder(
                self.participant,
                self.a,
                self.b,
                self.attributes,
                self.categories,
            )
            reversed_design = builder(
                self.participant,
                self.b,
                self.a,
                self.attributes,
                self.categories,
            )
            np.testing.assert_array_equal(
                original.difference,
                -reversed_design.difference,
            )

    def test_identical_profiles_have_zero_candidate_cost(self):
        for builder in (
            build_quadratic_profile_design,
            build_category_metric_design,
            build_compact_category_cross_design,
            build_cubic_category_cross_design,
            build_category_cross_design,
        ):
            design = builder(
                self.participant,
                self.participant,
                self.b,
                self.attributes,
                self.categories,
            )
            np.testing.assert_array_equal(
                design.cost_a,
                np.zeros_like(design.cost_a),
            )

    def test_nonnegative_fit_has_nonnegative_cost_coefficients(self):
        design = build_category_cross_design(
            self.participant,
            self.a,
            self.b,
            self.attributes,
            self.categories,
        )
        predictor = fit_metric(
            design,
            outcomes=np.array([1, 0, 1, 0]),
            train_mask=np.ones(4, dtype=bool),
            regularization_strength=0.1,
            nonnegative=True,
        )
        self.assertTrue((predictor.coefficients >= 0.0).all())

    def test_sparse_fit_removes_some_cross_coefficients(self):
        design = build_category_cross_design(
            self.participant,
            self.a,
            self.b,
            self.attributes,
            self.categories,
        )
        predictor = fit_metric(
            design,
            outcomes=np.array([1, 0, 1, 0]),
            train_mask=np.ones(4, dtype=bool),
            regularization_strength=0.1,
            l1_ratio=1.0,
        )
        self.assertTrue((predictor.coefficients == 0.0).any())


if __name__ == "__main__":
    unittest.main()
