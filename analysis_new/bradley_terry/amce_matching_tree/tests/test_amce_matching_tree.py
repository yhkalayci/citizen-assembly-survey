"""Invariants for the AMCE-ordered participant-matching tree."""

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

from ca_analysis.amce import candidate_rows, respondent_amce  # noqa: E402
from bradley_terry.amce_matching_tree.model import (  # noqa: E402
    AmceMatchingTreeTrainer,
    estimate_amce_order,
    ordered_match_directions,
)
from bradley_terry.data import load_scenario, respondent_split  # noqa: E402


class AmceMatchingTreeTests(unittest.TestCase):
    def test_first_unique_match_controls_the_decision(self):
        participant = pd.DataFrame(
            {"first": ["x", "x", "x"], "second": ["m", "m", "m"]}
        )
        candidate_a = pd.DataFrame(
            {"first": ["x", "z", "z"], "second": ["q", "m", "q"]}
        )
        candidate_b = pd.DataFrame(
            {"first": ["z", "z", "z"], "second": ["m", "q", "q"]}
        )
        directions, ranks = ordered_match_directions(
            participant,
            candidate_a,
            candidate_b,
            ("first", "second"),
        )
        np.testing.assert_array_equal(directions, [1, 1, 0])
        np.testing.assert_array_equal(ranks, [1, 2, 0])

    def test_swapping_candidates_negates_every_resolved_decision(self):
        participant = pd.DataFrame(
            {"color": ["red", "blue"], "shape": ["round", "square"]}
        )
        candidate_a = pd.DataFrame(
            {"color": ["red", "green"], "shape": ["square", "square"]}
        )
        candidate_b = pd.DataFrame(
            {"color": ["blue", "blue"], "shape": ["round", "round"]}
        )
        forward, forward_ranks = ordered_match_directions(
            participant,
            candidate_a,
            candidate_b,
            ("color", "shape"),
        )
        reverse, reverse_ranks = ordered_match_directions(
            participant,
            candidate_b,
            candidate_a,
            ("color", "shape"),
        )
        np.testing.assert_array_equal(forward, -reverse)
        np.testing.assert_array_equal(forward_ranks, reverse_ranks)

    def test_amce_order_is_decreasing_absolute_training_effect(self):
        participant = pd.DataFrame(
            {
                "strong": ["x", "x", "x", "x"],
                "weak": ["m", "m", "m", "m"],
            }
        )
        candidate_a = pd.DataFrame(
            {
                "strong": ["x", "z", "x", "z"],
                "weak": ["m", "q", "q", "m"],
            }
        )
        candidate_b = pd.DataFrame(
            {
                "strong": ["z", "x", "z", "x"],
                "weak": ["q", "m", "m", "q"],
            }
        )
        y = np.array([1, 0, 1, 0])
        order = estimate_amce_order(
            participant,
            candidate_a,
            candidate_b,
            y,
            np.array(["r1", "r1", "r2", "r2"]),
            ("strong", "weak"),
        )
        self.assertEqual(list(order["attribute"]), ["strong", "weak"])
        self.assertTrue(
            np.all(
                order["magnitude"].to_numpy()[:-1]
                >= order["magnitude"].to_numpy()[1:]
            )
        )

    def test_fitted_tree_has_finite_symmetric_scores(self):
        participant = pd.DataFrame(
            {"color": ["red", "red", "blue", "blue"] * 4}
        )
        candidate_a = pd.DataFrame(
            {"color": ["red", "green", "blue", "green"] * 4}
        )
        candidate_b = pd.DataFrame(
            {"color": ["green", "red", "green", "blue"] * 4}
        )
        y = np.array([1, 0, 1, 0] * 4)
        ids = np.repeat(["r1", "r2", "r3", "r4"], 4)
        predictor = AmceMatchingTreeTrainer(("color",)).fit(
            participant,
            candidate_a,
            candidate_b,
            y,
            ids,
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

    def test_training_estimates_match_project_amce_definition(self):
        data = load_scenario(
            ANALYSIS_DIR / "data" / "comparisons.csv",
            "general",
            task_scope="direct",
        )
        train, _ = respondent_split(
            data,
            test_fraction=0.15,
            seed=20260719,
        )
        participant, candidate_a, candidate_b, y = data.profiles(train)
        observed = estimate_amce_order(
            participant,
            candidate_a,
            candidate_b,
            y,
            data.respondent_ids[train],
            data.attributes,
        ).set_index("attribute")["estimate"]

        reference_frame = data.frame.loc[train].copy()
        reference_frame["condition"] = data.condition
        expected = respondent_amce(
            candidate_rows(reference_frame, data.condition),
            data.condition,
        ).set_index("attribute")["estimate"]
        np.testing.assert_allclose(
            observed.loc[list(data.attributes)].to_numpy(),
            expected.loc[list(data.attributes)].to_numpy(),
            atol=1e-15,
            rtol=0.0,
        )


if __name__ == "__main__":
    unittest.main()
