"""Fast invariants for the analysis pipeline."""

from __future__ import annotations

import json
import hashlib
import sys
import unittest
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ANALYSIS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from ca_analysis.config import CONDITIONS, DATA_DIR  # noqa: E402
from ca_analysis.flanigan_leximin import (  # noqa: E402
    IMPLEMENTATION_PATH,
    IMPLEMENTATION_SHA256,
    REGIMES,
    _load_replication,
    _solver_inputs,
)
from ca_analysis.scipy_solver_compat import Model as ScipyModel  # noqa: E402
from ca_analysis.sampling_algorithms import hamilton_targets  # noqa: E402
from ca_analysis.structural import build_choice_data, respondent_splits  # noqa: E402


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.participants = pd.read_csv(DATA_DIR / "participants.csv", keep_default_na=False)
        cls.comparisons = pd.read_csv(DATA_DIR / "comparisons.csv", keep_default_na=False)

    def test_condition_counts(self):
        self.assertEqual(Counter(self.participants["condition"]), {
            "general_with_party": 1151,
            "climate_without_party": 1151,
            "climate_with_party": 576,
        })

    def test_both_surveys_use_second_to_ninety_eighth_percentile_screen(self):
        manifest = json.loads((DATA_DIR / "manifest.json").read_text())
        audit = manifest["audit"]
        self.assertEqual(audit["independent_raw"], 1228)
        self.assertEqual(audit["independent_eligible_before_duration_screen"], 1199)
        self.assertEqual(audit["independent_removed_by_duration_screen"], 48)
        self.assertEqual(audit["independent_included"], 1151)
        self.assertEqual(audit["joint_prefilter_raw"], 609)
        self.assertEqual(audit["joint_eligible_before_duration_screen"], 602)
        self.assertEqual(audit["joint_removed_by_duration_screen"], 26)
        self.assertEqual(audit["joint_included"], 576)
        for source in ("independent", "correlated"):
            rules = " ".join(manifest["rules"][source])
            self.assertIn("2nd-98th percentile", rules)

    def test_clean_release_data_excludes_platform_identifiers(self):
        self.assertNotIn("prolific_id", self.participants.columns)
        self.assertTrue(
            self.participants["respondent_id"].str.fullmatch(r"respondent_\d{4}").all()
        )
        for frame in (self.participants, self.comparisons):
            text_columns = frame.select_dtypes(include="object")
            self.assertFalse(
                text_columns.apply(
                    lambda column: column.str.contains("@", regex=False).any()
                ).any()
            )
            self.assertFalse(
                text_columns.apply(
                    lambda column: column.str.contains("browser-", regex=False).any()
                ).any()
            )

    def test_condition_attribute_contract(self):
        self.assertNotIn("climate_concern", CONDITIONS["general_with_party"]["attributes"])
        self.assertNotIn("political_alignment", CONDITIONS["climate_without_party"]["attributes"])
        self.assertIn("political_alignment", CONDITIONS["climate_with_party"]["attributes"])
        self.assertIn("climate_concern", CONDITIONS["climate_with_party"]["attributes"])

    def test_respondent_splits_do_not_leak(self):
        data = build_choice_data(
            self.comparisons, "climate_with_party",
            list(CONDITIONS["climate_with_party"]["attributes"]),
        )
        for _, train, test in respondent_splits(data, 3):
            self.assertFalse(set(data.respondent_ids[train]) & set(data.respondent_ids[test]))
            self.assertTrue(np.all(train ^ test))

    def test_hamilton_targets_sum_to_panel_size(self):
        frame = self.participants[self.participants["condition"] == "climate_with_party"]
        pool = frame[["respondent_id", "gender", "climate_concern"]].to_dict("records")
        targets = hamilton_targets(pool, ["gender", "climate_concern"], 40)
        self.assertEqual(sum(targets["gender"].values()), 40)
        self.assertEqual(sum(targets["climate_concern"].values()), 40)

    def test_leximin_uses_audited_source_and_exact_quota_inputs(self):
        self.assertEqual(
            hashlib.sha256(IMPLEMENTATION_PATH.read_bytes()).hexdigest(),
            IMPLEMENTATION_SHA256,
        )
        released = _load_replication()
        self.assertIs(released.mip.Model, ScipyModel)
        self.assertIs(released.grb.Model, ScipyModel)
        frame = self.participants[
            self.participants["condition"] == "climate_with_party"
        ]
        features = REGIMES["demographic_plus_party_quotas"]
        pool = frame[["respondent_id", *features]].to_dict("records")
        targets, categories, people, columns = _solver_inputs(pool, features, 40)
        self.assertEqual(set(people), set(columns))
        for feature, values in categories.items():
            for value, bounds in values.items():
                target = targets[feature][value]
                self.assertEqual(bounds["min"], max(0, target - 1))
                self.assertEqual(bounds["max"], min(40, target + 1))

    def test_later_pool_quota_outputs_are_released_leximin_distributions(self):
        for regime in REGIMES:
            prefix = ANALYSIS_DIR / "results" / "tables" / f"flanigan_leximin_{regime}"
            metadata = json.loads(Path(f"{prefix}_metadata.json").read_text())
            tv = pd.read_csv(Path(f"{prefix}_climate_tv.csv"))
            self.assertEqual(metadata["algorithm"], "LEXIMIN")
            self.assertEqual(metadata["source_sha256"], IMPLEMENTATION_SHA256)
            self.assertIn("SciPy", metadata["solver_backend"])
            self.assertFalse(metadata["household_constraints"])
            self.assertEqual(metadata["sampled_panels"], 250)
            self.assertEqual(len(tv), 250)
            audit = metadata["distribution_audit"]
            self.assertTrue(audit["all_supported_committees_feasible"])
            self.assertEqual(audit["maximum_quota_violation_seats"], 0)
            self.assertAlmostEqual(audit["probabilities_sum"], 1.0, places=8)

    def test_first_survey_quota_replication_uses_one_aligned_record_per_person(self):
        general = self.participants[
            self.participants["condition"] == "general_with_party"
        ].set_index("respondent_id")
        climate = self.participants[
            self.participants["condition"] == "climate_without_party"
        ].set_index("respondent_id")
        self.assertEqual(len(general), 1151)
        self.assertEqual(set(general.index), set(climate.index))
        attributes = [
            *REGIMES["all_observed_quotas"],
        ]
        pd.testing.assert_frame_equal(
            general[attributes].sort_index(), climate[attributes].sort_index()
        )

        summary = pd.read_csv(
            ANALYSIS_DIR / "results" / "tables" / "sampling_tv_summary_first_survey.csv"
        ).set_index("method")
        self.assertEqual(set(summary.index), {
            "uniform_random", "demographic_quotas",
            "demographic_plus_party_quotas", "all_observed_quotas",
        })
        self.assertLess(
            abs(summary.loc["demographic_plus_party_quotas", "mean"]
                - summary.loc["uniform_random", "mean"]),
            0.005,
        )
        self.assertLess(
            summary.loc["all_observed_quotas", "mean"],
            summary.loc["uniform_random", "mean"] - 0.05,
        )
        for regime in REGIMES:
            metadata = json.loads((
                ANALYSIS_DIR / "results" / "tables"
                / f"flanigan_leximin_first_survey_{regime}_metadata.json"
            ).read_text())
            self.assertEqual(metadata["condition"], "general_with_party")
            self.assertEqual(metadata["pool_size"], 1151)
            self.assertEqual(metadata["sampled_panels"], 250)
            self.assertEqual(metadata["source_sha256"], IMPLEMENTATION_SHA256)
            self.assertIn("SciPy", metadata["solver_backend"])
            audit = metadata["distribution_audit"]
            self.assertTrue(audit["all_supported_committees_feasible"])
            self.assertEqual(audit["maximum_quota_violation_seats"], 0)
            self.assertAlmostEqual(audit["probabilities_sum"], 1.0, places=8)

    def test_dilemma_counts_reproduce_verified_batch(self):
        summary_path = ANALYSIS_DIR / "results" / "tables" / "party_vs_climate_dilemma_summary.json"
        summary = json.loads(summary_path.read_text())
        self.assertEqual(summary["dilemmas"], 760)
        self.assertEqual(summary["respondents"], 433)
        self.assertEqual(summary["party_match_chosen"], 391)
        self.assertEqual(summary["climate_match_chosen"], 369)

    def test_amce_extensions_apply_paper_support_rules(self):
        filtered = pd.read_csv(
            ANALYSIS_DIR / "results" / "tables" / "amce_filtered_segments.csv"
        )
        cross = pd.read_csv(
            ANALYSIS_DIR / "results" / "tables" / "amce_cross_value_effects.csv"
        )
        self.assertTrue((filtered["respondents_with_both_states"] >= 30).all())
        supported_nonbaseline = cross[cross["supported"] & ~cross["baseline"]]
        self.assertTrue((supported_nonbaseline["respondents"] >= 10).all())
        unsupported_nonbaseline = cross[~cross["supported"] & ~cross["baseline"]]
        self.assertTrue((unsupported_nonbaseline["respondents"] < 10).all())

        # The clean implementation exactly reproduces a published notebook cell.
        green_reform = cross[
            (cross["condition"] == "general_with_party")
            & (cross["attribute"] == "political_alignment")
            & (cross["respondent_value"] == "Green")
            & (cross["candidate_value"] == "Reform")
        ].iloc[0]
        self.assertAlmostEqual(green_reform["estimate"], -0.8421052631578947)

    def test_mahalanobis_outputs_are_psd(self):
        parameters = pd.read_csv(ANALYSIS_DIR / "results" / "tables" / "structural_parameters.csv")
        # The fitter constructs M=L.T@L; diagonal entries therefore cannot be negative.
        diagonal = parameters[
            (parameters["model"] == "mahalanobis")
            & parameters["parameter"].map(lambda value: value.split("*")[0] == value.split("*")[-1])
        ]
        self.assertTrue((diagonal["value"] >= -1e-10).all())

    def test_political_alignment_repetitions_are_paired(self):
        path = ANALYSIS_DIR / "results" / "tables" / "party_climate_models_1000_split_results.csv"
        results = pd.read_csv(path)
        self.assertEqual(len(results), 1000)
        self.assertEqual(results["split"].nunique(), 1000)
        self.assertTrue((results["test_respondents"] == 86).all())
        for column in ("demographics_plus_party_accuracy", "demographics_plus_climate_accuracy", "all_attributes_accuracy"):
            self.assertTrue(results[column].between(0, 1).all())
        summary_path = ANALYSIS_DIR / "results" / "tables" / "party_climate_models_1000_split_summary.json"
        summary = json.loads(summary_path.read_text())
        self.assertEqual(summary["respondents"], 576)
        for model in ("demographics_plus_party", "demographics_plus_climate", "all_attributes"):
            estimate = summary["mean_accuracy_summary"][model]
            self.assertLess(estimate["ci_95_low"], estimate["mean"])
            self.assertGreater(estimate["ci_95_high"], estimate["mean"])
        comparisons = {row["contrast"]: row for row in summary["paired_comparisons"]}
        self.assertTrue(comparisons["all_attributes_minus_demographics_plus_party"]["reject_equal_accuracy"])
        self.assertTrue(comparisons["all_attributes_minus_demographics_plus_climate"]["reject_equal_accuracy"])
        self.assertFalse(comparisons["demographics_plus_party_minus_demographics_plus_climate"]["reject_equal_accuracy"])

    def test_joint_party_concern_contrast_is_formally_estimated(self):
        contrast = pd.read_csv(
            ANALYSIS_DIR / "results" / "tables" / "amce_joint_party_concern_contrast.csv"
        ).iloc[0]
        self.assertEqual(contrast["condition"], "climate_with_party")
        self.assertEqual(contrast["respondents"], 576)
        numeric = contrast[["estimate", "standard_error", "two_sided_p_value"]].astype(float)
        self.assertTrue(np.isfinite(numeric).all())
        self.assertLess(contrast["estimate"], 0)
        self.assertLess(contrast["ci_high"], 0)
        self.assertLess(contrast["two_sided_p_value"], 0.05)

    def test_direct_choice_audit_uses_paired_respondent_splits(self):
        summary = pd.read_csv(
            ANALYSIS_DIR / "results" / "tables" / "direct_choice_summary.csv"
        )
        self.assertEqual(len(summary), 9)
        self.assertTrue((summary["splits"] == 20).all())
        for metric in ("mean_accuracy", "mean_respondent_accuracy", "mean_brier_score"):
            self.assertTrue(summary[metric].between(0, 1).all())
        self.assertTrue((summary["mean_log_loss"] >= 0).all())
        pivot = summary.pivot(index="condition", columns="model", values="mean_accuracy")
        self.assertTrue((pivot["weighted_distance"] > pivot["equal_matching"]).all())

        split_results = pd.read_csv(
            ANALYSIS_DIR / "results" / "tables" / "direct_choice_split_results.csv"
        )
        counts = split_results.groupby(["condition", "model"])["split"].nunique()
        self.assertTrue((counts == 20).all())

    def test_sampling_robustness_scopes_proxy_claim(self):
        summary = pd.read_csv(
            ANALYSIS_DIR / "results" / "tables"
            / "sampling_robustness_summary_first_survey.csv"
        )
        quota = summary[summary["tolerance_seats"] >= 0]
        self.assertEqual(set(quota["panel_size"]), {20, 40, 60, 80})
        self.assertEqual(set(quota["tolerance_seats"]), {0, 1, 2})
        direct = quota[quota["method"] == "all_observed_quotas"]
        self.assertEqual(len(direct), 12)
        self.assertTrue((direct["feasibility_rate"] == 1).all())
        self.assertTrue((direct["delta_mean_tv_from_uniform"] < 0).all())
        exact_intersection = quota[
            (quota["method"] == "demographic_plus_age_gender_quotas")
            & (quota["tolerance_seats"] == 0)
        ]
        self.assertEqual(len(exact_intersection), 4)
        feasibility = exact_intersection.set_index("panel_size")["feasibility_rate"]
        self.assertTrue((feasibility.loc[[20, 40, 60]] == 0).all())
        self.assertEqual(feasibility.loc[80], 1)

    def test_sample_composition_outputs_cover_all_audited_attributes(self):
        summary = pd.read_csv(
            ANALYSIS_DIR / "results" / "tables" / "sample_composition_summary.csv"
        )
        expected = set(CONDITIONS["climate_with_party"]["attributes"])
        self.assertEqual(set(summary["attribute"]), expected)
        self.assertTrue(summary["total_variation_between_samples"].between(0, 1).all())


if __name__ == "__main__":
    unittest.main()
