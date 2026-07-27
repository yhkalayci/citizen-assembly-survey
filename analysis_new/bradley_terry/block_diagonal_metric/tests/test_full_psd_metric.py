"""Tests for the full cross-attribute PSD metric."""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from bradley_terry.block_diagonal_metric.full_psd_model import (
    build_full_psd_design,
    fit_full_psd_metric,
)


class FullPSDMetricTests(unittest.TestCase):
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
        self.design = build_full_psd_design(
            self.participant,
            self.candidate_a,
            self.candidate_b,
            self.attributes,
            category_profiles=categories,
        )

    def test_design_contains_cross_attribute_parameters(self) -> None:
        self.assertEqual(self.design.dimension, 2)
        self.assertEqual(self.design.parameter_count, 3)
        self.assertEqual(self.design.row_count, len(self.outcomes))

    def test_fitted_matrix_is_symmetric_psd(self) -> None:
        predictor = fit_full_psd_metric(
            self.design,
            self.outcomes,
            regularization_strength=0.05,
        )
        np.testing.assert_allclose(
            predictor.matrix,
            predictor.matrix.T,
            atol=1e-10,
        )
        self.assertGreaterEqual(
            float(np.linalg.eigvalsh(predictor.matrix).min()),
            -1e-8,
        )

    def test_candidate_swap_negates_score(self) -> None:
        predictor = fit_full_psd_metric(
            self.design,
            self.outcomes,
            regularization_strength=0.05,
        )
        swapped = build_full_psd_design(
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

    def test_square_root_quadratic_form_obeys_triangle_inequality(self) -> None:
        predictor = fit_full_psd_metric(
            self.design,
            self.outcomes,
            regularization_strength=0.05,
        )
        transform_values, transform_vectors = np.linalg.eigh(predictor.matrix)
        transform = (
            np.sqrt(np.maximum(transform_values, 0.0))[:, None]
            * transform_vectors.T
        )
        points = np.asarray([
            [0.0, 0.0],
            [1.0, 0.0],
            [0.0, 1.0],
        ])
        embedded = points @ transform.T
        distances = np.linalg.norm(
            embedded[:, None, :] - embedded[None, :, :],
            axis=2,
        )
        for first in range(3):
            for second in range(3):
                for third in range(3):
                    self.assertLessEqual(
                        distances[first, third],
                        distances[first, second] + distances[second, third] + 1e-8,
                    )


if __name__ == "__main__":
    unittest.main()
