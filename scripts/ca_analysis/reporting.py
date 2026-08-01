"""Write one concise index of the generated paper-facing results."""

from __future__ import annotations

import json

import pandas as pd

from .config import REPORTS_DIR, TABLES_DIR


def run() -> None:
    amce = pd.read_csv(TABLES_DIR / "amce_primary_all.csv")
    predictive = pd.read_csv(TABLES_DIR / "predictive_model_summary.csv")
    sampling = pd.read_csv(TABLES_DIR / "sampling_tv_summary_first_survey.csv")
    open_ended = json.loads((TABLES_DIR / "open_ended_summary.json").read_text())
    lines = [
        "# Generated paper results",
        "",
        "This file is an index; all machine-readable results are in `../tables/` ",
        "and model diagnostics are in `../models/`.",
        "",
        "## Primary mismatch AMCEs",
        "",
        "| Task | Dominant attribute | Estimate | 95% interval |",
        "|---|---|---:|---:|",
    ]
    for condition, attribute, label in (
        ("general_with_party", "political_alignment", "General Assembly"),
        ("climate_without_party", "climate_concern", "Climate concern only"),
    ):
        row = amce[
            (amce["condition"] == condition) & (amce["attribute"] == attribute)
        ].iloc[0]
        lines.append(
            f"| {label} | {attribute} | {row['estimate']:.3f} | "
            f"[{row['ci_low']:.3f}, {row['ci_high']:.3f}] |"
        )
    lines.extend(
        [
            "",
            "## Predictive hierarchy",
            "",
            "| Task | Model | Train accuracy | Test accuracy |",
            "|---|---|---:|---:|",
        ]
    )
    selected = predictive[predictive["model"].isin(
        [
            "attribute_match_count",
            "party_match_else_random",
            "climate_match_else_random",
            "amce_matching_tree",
            "weighted_l1",
            "weighted_l2",
            "conditional_bt",
        ]
    )]
    for row in selected.itertuples(index=False):
        if row.model == "party_match_else_random" and row.scenario == "climate":
            continue
        if row.model == "climate_match_else_random" and row.scenario != "climate":
            continue
        lines.append(
            f"| {row.scenario} | {row.model} | {row.mean_train_accuracy:.3f} | "
            f"{row.mean_test_accuracy:.3f} |"
        )
    lines.extend(
        [
            "",
            "## Omitted climate-concern audit",
            "",
            "| Method | Mean TV |",
            "|---|---:|",
        ]
    )
    for row in sampling.itertuples(index=False):
        lines.append(f"| {row.method} | {row.mean:.4f} |")
    lines.extend(
        [
            "",
            "## Open-ended coverage",
            "",
            f"{open_ended['nonempty_responses']} non-empty responses; "
            f"{open_ended['named_additional_theme']} named at least one "
            "additional theme.",
            "",
        ]
    )
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "RESULTS.md").write_text("\n".join(lines))
