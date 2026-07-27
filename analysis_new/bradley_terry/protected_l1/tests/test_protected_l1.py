"""Invariants for protected Weighted L1 prediction."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve()
ANALYSIS_DIR = HERE.parents[3]
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.protected_l1.model import (  # noqa: E402
    ProtectedL1Predictor,
    ProtectedL1Trainer,
)
from ca_analysis.structural import ChoiceData, fit_weighted  # noqa: E402


def _data(distance1: list[list[float]], distance2: list[list[float]]) -> ChoiceData:
    rows = len(distance1)
    return ChoiceData(
        respondent_ids=np.array([f"p{i}" for i in range(rows)]),
        task_types=np.repeat("pairwise", rows),
        task_indices=np.arange(rows).astype(str),
        y=np.where(np.arange(rows) % 2 == 0, 1.0, -1.0),
        distance1=np.asarray(distance1, dtype=float),
        distance2=np.asarray(distance2, dtype=float),
        features=["party", "other"],
    )


class ProtectedL1Tests(unittest.TestCase):
    def test_unique_match_overrides_conflicting_l1_direction(self):
        data = _data([[0.0, 1.0]], [[1.0, 0.0]])
        predictor = ProtectedL1Predictor(
            features=("party", "other"),
            weights=np.array([1.0, 2.0]),
            focal_attribute="party",
        )
        self.assertLess(predictor.base_scores(data)[0], 0.0)
        self.assertGreater(predictor.decision_function(data)[0], 0.0)

    def test_fallback_rows_retain_exact_weighted_l1_scores(self):
        data = _data(
            [[0.0, 1.0], [1.0, 1.0]],
            [[0.0, 0.0], [1.0, 0.0]],
        )
        predictor = ProtectedL1Predictor(
            features=("party", "other"),
            weights=np.array([1.0, 2.0]),
            focal_attribute="party",
        )
        np.testing.assert_array_equal(
            predictor.decision_function(data),
            predictor.base_scores(data),
        )

    def test_trainer_uses_identical_weighted_l1_fit(self):
        data = _data(
            [[0.0, 1.0], [1.0, 0.2], [0.0, 0.6], [1.0, 0.8]],
            [[1.0, 0.0], [0.0, 0.7], [1.0, 0.4], [0.0, 0.1]],
        )
        mask = np.ones(len(data.y), dtype=bool)
        expected = fit_weighted(data, mask, penalty=0.01)
        fitted = ProtectedL1Trainer("party").fit(data, mask)
        np.testing.assert_array_equal(fitted.weights, expected)


if __name__ == "__main__":
    unittest.main()
