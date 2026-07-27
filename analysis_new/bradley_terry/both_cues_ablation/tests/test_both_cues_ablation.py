"""Checks for the both-cues feature-ablation summaries."""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from bradley_terry.both_cues_ablation.run import (
    _bootstrap_mean_ci,
    _participant_contrasts,
)


class BothCuesAblationTests(unittest.TestCase):
    def test_bootstrap_mean_ci_tracks_positive_mean(self) -> None:
        mean, lower, upper, p_value = _bootstrap_mean_ci(
            np.array([0.1, 0.2, 0.3, 0.4]),
            samples=2_000,
            rng=np.random.default_rng(7),
        )
        self.assertAlmostEqual(mean, 0.25)
        self.assertGreater(lower, 0.0)
        self.assertGreater(upper, lower)
        self.assertEqual(p_value, 0.0)

    def test_participant_contrasts_are_paired_within_rows(self) -> None:
        rows = []
        for model in ("weighted_l1", "conditional_bt"):
            for feature_set, correctness, loss in (
                ("demographics", 0.0, 0.8),
                ("demographics_party", 0.5, 0.7),
                ("demographics_concern", 0.5, 0.6),
                ("demographics_both", 1.0, 0.4),
            ):
                rows.append(
                    {
                        "model": model,
                        "feature_set": feature_set,
                        "split": 0,
                        "seed": 1,
                        "comparison_index": 5,
                        "respondent_id": "r1",
                        "outcome": 1,
                        "correctness": correctness,
                        "log_loss": loss,
                        "brier_score": loss / 2,
                    }
                )
        result = _participant_contrasts(pd.DataFrame(rows))
        selected = result[
            (result["model"] == "weighted_l1")
            & (result["contrast"] == "both_vs_party")
        ].iloc[0]
        self.assertAlmostEqual(selected["accuracy_gain"], 0.5)
        self.assertAlmostEqual(selected["log_loss_reduction"], 0.3)


if __name__ == "__main__":
    unittest.main()
