"""Validation tests for the exploratory pooled cross-survey AMCE."""

from __future__ import annotations

import unittest

import pandas as pd

from alternative.run_pooled_amce import (
    build_pooled_candidate_rows,
    compute_filtered_amce,
    filtered_segment_counts,
    input_counts,
    pooled_respondent_amce,
    selection_counts,
)
from ca_analysis.config import DATA_DIR, DEMOGRAPHIC_ATTRIBUTES


class PooledAlternativeAmceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        comparisons = pd.read_csv(DATA_DIR / "comparisons.csv", keep_default_na=False)
        cls.pooled = build_pooled_candidate_rows(comparisons)
        cls.counts = selection_counts(cls.pooled)
        cls.results = pooled_respondent_amce(cls.pooled, cls.counts)
        cls.segment_counts = filtered_segment_counts(cls.pooled)
        cls.filtered = compute_filtered_amce(cls.pooled)

    def test_input_scope_and_survey_namespacing(self) -> None:
        self.assertEqual(self.pooled["survey"].nunique(), 2)
        self.assertEqual(self.pooled["condition"].nunique(), 3)
        self.assertEqual(self.pooled["respondent_id"].nunique(), 1727)
        self.assertEqual(len(self.pooled), 34540)
        self.assertEqual(int(self.pooled["chosen"].sum()), 17270)

    def test_condition_counts_match_clean_manifest(self) -> None:
        counts = input_counts(self.pooled).set_index("condition")
        self.assertEqual(int(counts.loc["general_with_party", "pairwise_choices"]), 5755)
        self.assertEqual(int(counts.loc["climate_without_party", "pairwise_choices"]), 5755)
        self.assertEqual(int(counts.loc["climate_with_party", "pairwise_choices"]), 5760)

    def test_every_attribute_accounts_for_every_choice(self) -> None:
        for _, part in self.counts.groupby("attribute"):
            self.assertEqual(int(part["candidate_rows"].sum()), 34540)
            self.assertEqual(int(part["selected_count"].sum()), 17270)

    def test_outputs_cover_only_shared_demographics(self) -> None:
        self.assertEqual(set(self.results["attribute"]), set(DEMOGRAPHIC_ATTRIBUTES))
        self.assertNotIn("political_alignment", set(self.results["attribute"]))
        self.assertNotIn("climate_concern", set(self.results["attribute"]))
        self.assertTrue((self.results["estimate"] < 0).all())
        self.assertTrue((self.results["ci_high"] < 0).all())

    def test_filtered_analysis_uses_supported_demographic_segments_only(self) -> None:
        self.assertTrue((self.filtered["respondents_with_both_states"] >= 30).all())
        self.assertTrue((self.filtered["segment_respondents"] >= 30).all())
        self.assertEqual(
            set(self.filtered["segment_attribute"]), set(DEMOGRAPHIC_ATTRIBUTES)
        )
        self.assertEqual(set(self.filtered["attribute"]), set(DEMOGRAPHIC_ATTRIBUTES))
        self.assertNotIn("political_alignment", set(self.filtered["segment_attribute"]))
        self.assertNotIn("climate_concern", set(self.filtered["attribute"]))

    def test_small_segments_are_recorded_but_not_estimated(self) -> None:
        unsupported = self.segment_counts[
            ~self.segment_counts["passes_minimum_support"]
        ]
        self.assertTrue((unsupported["segment_respondents"] < 30).all())
        unsupported_pairs = set(zip(
            unsupported["segment_attribute"], unsupported["segment_value"]
        ))
        estimated_pairs = set(zip(
            self.filtered["segment_attribute"], self.filtered["segment_value"]
        ))
        self.assertTrue(unsupported_pairs.isdisjoint(estimated_pairs))


if __name__ == "__main__":
    unittest.main()
