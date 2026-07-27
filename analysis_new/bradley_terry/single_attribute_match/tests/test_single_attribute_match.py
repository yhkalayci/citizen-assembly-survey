"""Invariants for focal-attribute matching with random fallback."""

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

from bradley_terry.single_attribute_match.model import (  # noqa: E402
    SingleAttributeMatchTrainer,
    single_attribute_directions,
)


class SingleAttributeMatchTests(unittest.TestCase):
    def test_unique_match_and_random_fallback_directions(self):
        participant = pd.DataFrame({"party": ["A", "A", "A", "A"]})
        candidate_a = pd.DataFrame({"party": ["A", "B", "A", "B"]})
        candidate_b = pd.DataFrame({"party": ["B", "A", "A", "B"]})
        directions = single_attribute_directions(
            participant,
            candidate_a,
            candidate_b,
            "party",
        )
        np.testing.assert_array_equal(directions, [1, -1, 0, 0])

    def test_unavailable_attribute_is_always_random(self):
        profiles = pd.DataFrame({"age": ["young", "old"]})
        directions = single_attribute_directions(
            profiles,
            profiles,
            profiles,
            "party",
        )
        np.testing.assert_array_equal(directions, [0, 0])

    def test_swapping_candidates_negates_scores(self):
        participant = pd.DataFrame({"party": ["A", "A", "B", "B"]})
        candidate_a = pd.DataFrame({"party": ["A", "B", "B", "A"]})
        candidate_b = pd.DataFrame({"party": ["B", "A", "A", "B"]})
        predictor = SingleAttributeMatchTrainer("party").fit(
            participant,
            candidate_a,
            candidate_b,
            np.array([1, 0, 1, 0]),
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
        np.testing.assert_allclose(forward, -reverse)


if __name__ == "__main__":
    unittest.main()
