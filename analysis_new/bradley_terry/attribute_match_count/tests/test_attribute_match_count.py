"""Invariants for the unweighted attribute-match-count model."""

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

from bradley_terry.attribute_match_count.model import (  # noqa: E402
    AttributeMatchCountTrainer,
    attribute_match_differences,
)


class AttributeMatchCountTests(unittest.TestCase):
    @staticmethod
    def _profiles():
        participant = pd.DataFrame(
            {
                "color": ["red", "blue", "red"],
                "shape": ["round", "square", "round"],
            }
        )
        candidate_a = pd.DataFrame(
            {
                "color": ["red", "green", "blue"],
                "shape": ["round", "square", "round"],
            }
        )
        candidate_b = pd.DataFrame(
            {
                "color": ["blue", "blue", "red"],
                "shape": ["square", "round", "square"],
            }
        )
        return participant, candidate_a, candidate_b

    def test_counts_and_differences_are_exact(self):
        participant, candidate_a, candidate_b = self._profiles()
        a_count, b_count, difference = attribute_match_differences(
            participant,
            candidate_a,
            candidate_b,
            ("color", "shape"),
        )
        np.testing.assert_array_equal(a_count, [2, 1, 1])
        np.testing.assert_array_equal(b_count, [0, 1, 1])
        np.testing.assert_array_equal(difference, [2, 0, 0])

    def test_swapping_candidates_negates_scores(self):
        participant, candidate_a, candidate_b = self._profiles()
        y = np.array([1, 0, 1])
        predictor = AttributeMatchCountTrainer(("color", "shape")).fit(
            participant,
            candidate_a,
            candidate_b,
            y,
        )
        forward = predictor.decision_function(
            participant,
            candidate_a,
            candidate_b,
        )
        reverse = predictor.decision_function(
            participant,
            candidate_b,
            candidate_a,
        )
        self.assertTrue(np.isfinite(forward).all())
        np.testing.assert_allclose(forward, -reverse)

    def test_equal_match_counts_are_probability_ties(self):
        participant, candidate_a, candidate_b = self._profiles()
        predictor = AttributeMatchCountTrainer(("color", "shape")).fit(
            participant,
            candidate_a,
            candidate_b,
            np.array([1, 0, 1]),
        )
        scores = predictor.decision_function(
            participant,
            candidate_a,
            candidate_b,
        )
        np.testing.assert_allclose(scores[1:], [0.0, 0.0])


if __name__ == "__main__":
    unittest.main()
