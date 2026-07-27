"""Tests for the PSD metric plus skew-symmetric residual model."""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from bradley_terry.block_diagonal_metric.directed_model import (
    build_directed_metric_design,
    fit_directed_metric,
)


class DirectedMetricTests(unittest.TestCase):
    def setUp(self) -> None:
        self.attributes = ("group", "party")
        self.participant = pd.DataFrame({
            "group": ["a", "a", "b", "b", "c", "c"] * 5,
            "party": ["x", "y", "x", "y", "x", "y"] * 5,
        })
        self.candidate_a = pd.DataFrame({
            "group": ["a", "b", "b", "c", "c", "a"] * 5,
            "party": ["x", "x", "y", "y", "y", "x"] * 5,
        })
        self.candidate_b = pd.DataFrame({
            "group": ["b", "c", "a", "a", "b", "c"] * 5,
            "party": ["y", "y", "x", "x", "x", "y"] * 5,
        })
        self.outcomes = np.array([1, 1, 0, 1, 0, 0] * 5)
        categories = pd.concat(
            [self.participant, self.candidate_a, self.candidate_b],
            ignore_index=True,
        )
        self.design = build_directed_metric_design(
            self.participant,
            self.candidate_a,
            self.candidate_b,
            self.attributes,
            category_profiles=categories,
        )

    def test_parameter_count_matches_two_unordered_pair_blocks(self) -> None:
        self.assertEqual(self.design.metric_parameter_count, 4)
        self.assertEqual(self.design.skew_parameter_count, 4)
        self.assertEqual(self.design.parameter_count, 8)

    def test_metric_blocks_are_psd_and_residuals_are_skew(self) -> None:
        predictor = fit_directed_metric(
            self.design,
            self.outcomes,
            metric_regularization=0.01,
            skew_regularization=0.01,
        )
        for index in range(len(self.attributes)):
            self.assertGreaterEqual(
                float(np.linalg.eigvalsh(predictor.metric_block(index)).min()),
                -1e-8,
            )
            skew = predictor.skew_matrix(index)
            np.testing.assert_allclose(skew, -skew.T, atol=1e-10)
            np.testing.assert_allclose(np.diag(skew), 0.0, atol=1e-10)

    def test_candidate_swap_negates_score(self) -> None:
        predictor = fit_directed_metric(
            self.design,
            self.outcomes,
            metric_regularization=0.01,
            skew_regularization=0.01,
        )
        swapped = build_directed_metric_design(
            self.participant,
            self.candidate_b,
            self.candidate_a,
            self.attributes,
            category_profiles=pd.concat(
                [self.participant, self.candidate_a, self.candidate_b],
                ignore_index=True,
            ),
        )
        np.testing.assert_allclose(
            predictor.decision_function(self.design),
            -predictor.decision_function(swapped),
            atol=1e-10,
        )


if __name__ == "__main__":
    unittest.main()
