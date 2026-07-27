"""Invariants for the alternative intersectional panel experiment."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from alternative.run_intersectional_panel_comparison import (
    INTERSECTIONS,
    fair_greedy_capture_panel,
)


ANALYSIS_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = ANALYSIS_DIR / "alternative" / "results" / "intersectional_panels"


class IntersectionalPanelComparisonTests(unittest.TestCase):
    def test_fair_greedy_capture_returns_uniformly_sampled_representatives(self) -> None:
        locations = np.arange(18, dtype=float)
        distances = np.abs(locations[:, None] - locations[None, :])
        ids = np.array([f"person_{index}" for index in range(len(locations))])
        panel, diagnostics, excluded = fair_greedy_capture_panel(
            distances, ids, panel_size=4, rng=np.random.default_rng(7)
        )
        self.assertEqual(len(panel), 4)
        self.assertEqual(len(set(panel)), 4)
        self.assertEqual(len(diagnostics), 4)
        self.assertTrue(all(row["capture_size"] == 4 for row in diagnostics))
        self.assertEqual(len(excluded), 2)
        for row in diagnostics:
            self.assertIn(
                row["representative_id"], row["captured_member_ids"].split("|")
            )

    def test_registered_intersections_include_top_four_joint_set(self) -> None:
        self.assertEqual(len(INTERSECTIONS), 21)
        self.assertEqual(len(set(INTERSECTIONS)), 21)
        self.assertTrue(all(len(features) in (1, 2, 3, 4, 5) for features in INTERSECTIONS))
        for feature in (
            "climate_concern", "political_alignment", "age_group", "education_level",
            "region", "ethnicity", "gender", "disability_status", "area_type",
        ):
            self.assertIn((feature,), INTERSECTIONS)
        self.assertIn(("political_alignment", "climate_concern"), INTERSECTIONS)
        self.assertIn(
            ("political_alignment", "region", "climate_concern"), INTERSECTIONS
        )
        self.assertIn(
            (
                "political_alignment", "climate_concern", "age_group",
                "education_level",
            ),
            INTERSECTIONS,
        )
        self.assertIn(
            (
                "political_alignment", "climate_concern", "age_group",
                "education_level", "region",
            ),
            INTERSECTIONS,
        )

    def test_released_panel_outputs_have_requested_dimensions(self) -> None:
        members = pd.read_csv(RESULTS_DIR / "sampled_panel_members.csv")
        counts = members.groupby(["method", "repetition"]).agg(
            seats=("respondent_id", "size"),
            unique_people=("respondent_id", "nunique"),
        )
        self.assertEqual(set(members["method"]), {
            "quota_leximin", "metric_fair_greedy_capture",
        })
        self.assertEqual(len(counts), 500)
        self.assertTrue((counts["seats"] == 40).all())
        self.assertTrue((counts["unique_people"] == 40).all())

    def test_released_tv_outputs_are_complete_and_bounded(self) -> None:
        values = pd.read_csv(RESULTS_DIR / "intersectional_tv_by_panel.csv")
        comparison = pd.read_csv(RESULTS_DIR / "intersectional_tv_comparison.csv")
        self.assertEqual(len(values), 2 * 250 * 21)
        self.assertTrue(values["total_variation"].between(0, 1).all())
        self.assertEqual(len(comparison), 21)

    def test_released_capture_and_quota_audits_pass(self) -> None:
        capture = pd.read_csv(RESULTS_DIR / "metric_capture_diagnostics.csv")
        exclusions = pd.read_csv(RESULTS_DIR / "metric_capture_exclusions.csv")
        participants = pd.read_csv(ANALYSIS_DIR / "data" / "participants.csv")
        known = set(participants.loc[
            participants["condition"] == "climate_with_party", "respondent_id"
        ])
        quota = json.loads((RESULTS_DIR / "quota_metadata.json").read_text())
        self.assertEqual(len(capture), 250 * 40)
        self.assertTrue((capture["capture_size"] == 14).all())
        self.assertTrue((exclusions.groupby("repetition").size() == 16).all())
        self.assertTrue(
            (exclusions["status"] == "uniformly_excluded_before_capture").all()
        )
        self.assertTrue(capture.apply(
            lambda row: row["representative_id"] in row["captured_member_ids"].split("|"),
            axis=1,
        ).all())
        for repetition, groups in capture.groupby("repetition"):
            captured = [
                person_id
                for members in groups["captured_member_ids"]
                for person_id in members.split("|")
            ]
            excluded = set(exclusions.loc[
                exclusions["repetition"] == repetition, "respondent_id"
            ])
            self.assertEqual(len(captured), 560)
            self.assertEqual(len(set(captured)), 560)
            self.assertTrue(set(captured).isdisjoint(excluded))
            self.assertEqual(set(captured) | excluded, known)
        self.assertEqual(
            quota["distribution_audit"]["maximum_quota_violation_seats"], 0
        )
        self.assertTrue(
            quota["distribution_audit"]["all_supported_committees_feasible"]
        )


if __name__ == "__main__":
    unittest.main()
