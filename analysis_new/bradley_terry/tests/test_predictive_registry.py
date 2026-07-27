"""Invariants for the consolidated predictive-model comparison."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve()
BRADLEY_TERRY_DIR = HERE.parents[1]
ANALYSIS_DIR = BRADLEY_TERRY_DIR.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.data import load_scenario, respondent_split  # noqa: E402


class PredictiveRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = pd.read_csv(
            BRADLEY_TERRY_DIR / "predictive_models.csv"
        )
        cls.splits = pd.read_csv(
            BRADLEY_TERRY_DIR / "predictive_model_split_metrics.csv"
        )

    def test_complete_available_model_scenario_grid(self):
        self.assertEqual(len(self.summary), 28)
        self.assertEqual(len(self.splits), 560)
        counts = self.splits.groupby(["model", "scenario"])["split"].nunique()
        self.assertTrue((counts == 20).all())
        self.assertEqual(
            set(self.summary["model"]),
            {
                "weighted_l1",
                "category_metric",
                "sparse_cross_metric",
                "party_protected_l1",
                "climate_protected_l1",
                "attribute_match_count",
                "party_match_else_random",
                "climate_match_else_random",
                "amce_matching_tree",
                "regular_bt",
                "conditional_bt",
            },
        )

    def test_models_share_respondent_splits(self):
        aligned = self.splits.groupby(["scenario", "split"])[
            [
                "train_rows",
                "test_rows",
                "train_respondents",
                "test_respondents",
            ]
        ].nunique()
        self.assertTrue((aligned == 1).all().all())

    def test_all_repeated_splits_hold_out_entire_participants(self):
        for scenario in ("general", "climate", "climate_with_party"):
            data = load_scenario(
                ANALYSIS_DIR / "data" / "comparisons.csv",
                scenario,
                task_scope="direct",
            )
            for split in range(20):
                train, test = respondent_split(
                    data,
                    test_fraction=0.15,
                    seed=20260719 + split,
                )
                train_ids = set(data.respondent_ids[train])
                test_ids = set(data.respondent_ids[test])
                self.assertFalse(
                    train_ids & test_ids,
                    msg=f"Participant leakage in {scenario}, split {split}",
                )

    def test_dimension_search_contains_every_k_and_task(self):
        search = pd.read_csv(
            BRADLEY_TERRY_DIR / "ideal_point" / "dimension_search.csv"
        )
        self.assertEqual(len(search), 36)
        self.assertEqual(set(search["latent_dim"]), set(range(2, 11)))
        self.assertEqual(
            set(search["scenario"]),
            {
                "general",
                "climate",
                "climate_with_party",
                "average_all_tasks",
            },
        )
        counts = search.groupby("scenario")["latent_dim"].nunique()
        self.assertTrue(counts.eq(9).all())

    def test_subtracted_profile_bt_equals_main_effects_bt_on_real_splits(self):
        requested = pd.read_csv(
            BRADLEY_TERRY_DIR
            / "subtracted_profile_bt"
            / "results"
            / "split_metrics.csv"
        )
        main_effects = pd.read_csv(
            BRADLEY_TERRY_DIR
            / "results_main_effects"
            / "split_metrics.csv"
        )
        metrics = [
            "train_accuracy",
            "test_accuracy",
            "train_log_loss",
            "test_log_loss",
            "train_brier_score",
            "test_brier_score",
            "train_expected_calibration_error",
            "test_expected_calibration_error",
        ]
        np.testing.assert_array_equal(
            requested[["scenario", "split"]].to_numpy(),
            main_effects[["scenario", "split"]].to_numpy(),
        )
        np.testing.assert_allclose(
            requested[metrics].to_numpy(),
            main_effects[metrics].to_numpy(),
            atol=0.0,
            rtol=0.0,
        )

    def test_metrics_are_finite_and_bounded(self):
        metrics = [
            "train_accuracy",
            "test_accuracy",
            "train_brier_score",
            "test_brier_score",
            "train_ece_10",
            "test_ece_10",
        ]
        self.assertTrue(np.isfinite(self.splits[metrics]).all().all())
        self.assertTrue(
            self.splits[metrics].apply(lambda column: column.between(0, 1).all()).all()
        )
        self.assertTrue((self.splits["train_log_loss"] >= 0).all())
        self.assertTrue((self.splits["test_log_loss"] >= 0).all())

    def test_unavailable_focal_cues_are_omitted(self):
        unavailable = self.summary[
            (
                (self.summary["model"] == "climate_match_else_random")
                & (self.summary["scenario"] == "general")
            )
            | (
                (self.summary["model"] == "party_match_else_random")
                & (self.summary["scenario"] == "climate")
            )
        ]
        self.assertTrue(unavailable.empty)

    def test_protected_l1_is_only_in_its_requested_task(self):
        protected = self.summary[
            self.summary["model"].isin(
                ["party_protected_l1", "climate_protected_l1"]
            )
        ][["model", "scenario"]]
        self.assertEqual(
            set(map(tuple, protected.to_numpy())),
            {
                ("party_protected_l1", "general"),
                ("climate_protected_l1", "climate"),
                ("party_protected_l1", "climate_with_party"),
            },
        )

    def test_protected_l1_reuses_exact_weighted_l1_coefficients(self):
        baseline = pd.read_csv(
            BRADLEY_TERRY_DIR / "weighted_l1_split_weights.csv"
        )
        protected = pd.read_csv(
            BRADLEY_TERRY_DIR
            / "protected_l1"
            / "results"
            / "weights.csv"
        )
        keys = ["scenario", "split", "attribute"]
        baseline = baseline.merge(
            protected[keys].drop_duplicates(),
            on=keys,
            how="inner",
        ).sort_values(keys)
        protected = protected.sort_values(keys)
        np.testing.assert_array_equal(
            baseline[keys].to_numpy(),
            protected[keys].to_numpy(),
        )
        np.testing.assert_allclose(
            baseline["weight"].to_numpy(),
            protected["weight"].to_numpy(),
            atol=0.0,
            rtol=0.0,
        )

    def test_complex_metrics_improve_weighted_l1_in_every_task(self):
        indexed = self.summary.set_index(["model", "scenario"])
        for scenario in ("general", "climate", "climate_with_party"):
            baseline = indexed.loc[
                ("weighted_l1", scenario),
                "mean_test_accuracy",
            ]
            for model in ("category_metric", "sparse_cross_metric"):
                self.assertGreater(
                    indexed.loc[(model, scenario), "mean_test_accuracy"],
                    baseline,
                )

    def test_weighted_l1_is_the_large_margin_model(self):
        existing = pd.read_csv(
            BRADLEY_TERRY_DIR
            / "large_margin_l1"
            / "results"
            / "summary.csv"
        ).set_index("condition")
        weighted_l1 = self.summary[
            self.summary["model"] == "weighted_l1"
        ].set_index("condition")
        for condition in existing.index:
            self.assertAlmostEqual(
                weighted_l1.loc[condition, "mean_test_accuracy"],
                existing.loc[condition, "mean_test_accuracy"],
                places=12,
            )
            self.assertEqual(
                weighted_l1.loc[condition, "model_family"],
                "large_margin_metric",
            )


if __name__ == "__main__":
    unittest.main()
