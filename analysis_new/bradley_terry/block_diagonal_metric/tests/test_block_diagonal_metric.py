"""Unit tests for hinge-loss block-diagonal PSD metric learning."""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from bradley_terry.block_diagonal_metric.model import (
    build_block_diagonal_design,
    fit_block_diagonal_metric,
)


class BlockDiagonalMetricTests(unittest.TestCase):
    def setUp(self) -> None:
        self.attributes = ("age", "party")
        self.participant = pd.DataFrame({
            "age": ["young", "young", "old", "old"] * 8,
            "party": ["a", "b", "a", "b"] * 8,
        })
        self.candidate_a = pd.DataFrame({
            "age": ["young", "old", "old", "young"] * 8,
            "party": ["a", "a", "b", "b"] * 8,
        })
        self.candidate_b = pd.DataFrame({
            "age": ["old", "young", "young", "old"] * 8,
            "party": ["b", "b", "a", "a"] * 8,
        })
        self.outcomes = np.array([1, 1, 1, 0] * 8)
        categories = pd.concat(
            [self.participant, self.candidate_a, self.candidate_b],
            ignore_index=True,
        )
        self.design = build_block_diagonal_design(
            self.participant,
            self.candidate_a,
            self.candidate_b,
            self.attributes,
            category_profiles=categories,
        )

    def test_design_is_partitioned_by_attribute(self) -> None:
        self.assertEqual(self.design.block_sizes, (1, 1))
        self.assertEqual(self.design.block_dimensions, (1, 1))
        self.assertEqual(self.design.parameter_count, 2)
        self.assertEqual(self.design.row_count, len(self.outcomes))

    def test_fitted_blocks_are_positive_semidefinite(self) -> None:
        participant = pd.DataFrame({
            "group": ["a", "a", "b", "b", "c", "c"] * 4,
        })
        candidate_a = pd.DataFrame({
            "group": ["a", "b", "b", "c", "c", "a"] * 4,
        })
        candidate_b = pd.DataFrame({
            "group": ["b", "c", "a", "a", "b", "c"] * 4,
        })
        outcomes = np.array([1, 1, 0, 1, 0, 0] * 4)
        design = build_block_diagonal_design(
            participant,
            candidate_a,
            candidate_b,
            ("group",),
        )
        self.assertEqual(design.block_dimensions, (2,))
        self.assertEqual(design.block_sizes, (3,))
        predictor = fit_block_diagonal_metric(
            design,
            outcomes,
            regularization_strength=0.05,
            max_iter=300,
        )
        eigenvalues = np.linalg.eigvalsh(predictor.block_matrix(0))
        self.assertGreaterEqual(float(eigenvalues.min()), -1e-8)
        self.assertGreaterEqual(predictor.minimum_block_eigenvalue, -1e-8)

    def test_distances_are_symmetric_with_zero_diagonal(self) -> None:
        predictor = fit_block_diagonal_metric(
            self.design,
            self.outcomes,
            regularization_strength=0.05,
            max_iter=300,
        )
        for index in range(len(self.attributes)):
            distances = predictor.category_distance_matrix(index)
            np.testing.assert_allclose(distances, distances.T, atol=1e-10)
            np.testing.assert_allclose(np.diag(distances), 0.0, atol=1e-10)
            self.assertGreaterEqual(float(distances.min()), -1e-10)
            for first in range(len(distances)):
                for second in range(len(distances)):
                    for third in range(len(distances)):
                        self.assertLessEqual(
                            distances[first, third],
                            distances[first, second] + distances[second, third] + 1e-8,
                        )

    def test_candidate_swap_negates_score(self) -> None:
        predictor = fit_block_diagonal_metric(
            self.design,
            self.outcomes,
            regularization_strength=0.05,
            max_iter=300,
        )
        swapped = build_block_diagonal_design(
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

    def test_squared_hinge_variant_is_psd(self) -> None:
        predictor = fit_block_diagonal_metric(
            self.design,
            self.outcomes,
            regularization_strength=0.05,
            loss_function="squared_hinge",
            max_iter=300,
        )
        self.assertEqual(predictor.loss_function, "squared_hinge")
        for index in range(len(self.attributes)):
            self.assertGreaterEqual(
                float(np.linalg.eigvalsh(predictor.block_matrix(index)).min()),
                -1e-8,
            )


if __name__ == "__main__":
    unittest.main()
