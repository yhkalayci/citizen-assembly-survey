from __future__ import annotations

import numpy as np
import pandas as pd

from bradley_terry.participant_consistency.run import (
    _correctness,
    _distribution,
)


def test_correctness_uses_strict_and_half_tie_conventions() -> None:
    strict, symmetric, ties = _correctness(
        np.array([1, 0, 1, 0]),
        np.array([2.0, -1.0, 0.0, 0.5]),
    )

    np.testing.assert_array_equal(strict, np.array([1, 1, 0, 0]))
    np.testing.assert_array_equal(symmetric, np.array([1.0, 1.0, 0.5, 0.0]))
    np.testing.assert_array_equal(ties, np.array([0, 0, 1, 0]))


def test_distribution_includes_zero_share_cells() -> None:
    per_respondent = pd.DataFrame(
        {
            "scenario": ["general"] * 2,
            "condition": ["general_with_party"] * 2,
            "model": ["weighted_l1"] * 2,
            "split": [0, 0],
            "seed": [1, 1],
            "respondent_id": ["a", "b"],
            "choices": [2, 2],
            "strict_correct": [1, 2],
            "symmetric_correct": [1.0, 2.0],
            "ties": [0, 0],
            "strict_accuracy": [0.5, 1.0],
            "symmetric_accuracy": [0.5, 1.0],
        }
    )

    split_distribution, summary = _distribution(per_respondent)

    np.testing.assert_array_equal(
        split_distribution["correct_count"].to_numpy(),
        np.array([0, 1, 2]),
    )
    np.testing.assert_allclose(
        split_distribution["participant_share"].to_numpy(),
        np.array([0.0, 0.5, 0.5]),
    )
    assert np.isclose(summary["mean_participant_share"].sum(), 1.0)
