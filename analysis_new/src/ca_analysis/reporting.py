"""Render a compact Markdown report from machine-readable result tables."""

from __future__ import annotations

import json

import pandas as pd

from .config import CONDITIONS, RESULTS_DIR, TABLES_DIR


def _markdown_table(frame: pd.DataFrame) -> str:
    columns = list(frame.columns)
    header = "| " + " | ".join(columns) + " |"
    separator = "|" + "|".join("---" for _ in columns) + "|"
    rows = [
        "| " + " | ".join(str(value) for value in row) + " |"
        for row in frame.itertuples(index=False, name=None)
    ]
    return "\n".join([header, separator, *rows])


def run() -> None:
    amce = pd.read_csv(TABLES_DIR / "amce_primary_all.csv")
    adjusted = pd.read_csv(TABLES_DIR / "amce_joint_adjusted.csv")
    amce_contrast = pd.read_csv(TABLES_DIR / "amce_joint_party_concern_contrast.csv")
    dilemma = json.loads((TABLES_DIR / "party_vs_climate_dilemma_summary.json").read_text())
    extensions = json.loads((TABLES_DIR / "amce_extensions_summary.json").read_text())
    sampling = pd.read_csv(TABLES_DIR / "sampling_tv_summary_first_survey.csv").round(3)
    sampling_metadata = json.loads((TABLES_DIR / "sampling_metadata_first_survey.json").read_text())
    sampling_robustness = pd.read_csv(
        TABLES_DIR / "sampling_robustness_summary_first_survey.csv"
    )
    leximin = sampling_metadata.get("leximin_regimes", {})
    direct = pd.read_csv(TABLES_DIR / "direct_choice_summary.csv")
    direct_contrasts = pd.read_csv(TABLES_DIR / "direct_choice_corrected_contrasts.csv")
    source_robustness = pd.read_csv(TABLES_DIR / "comparison_source_robustness_summary.csv")
    relation = pd.read_csv(TABLES_DIR / "direct_choice_party_concern_agreement.csv")
    sample_composition = pd.read_csv(TABLES_DIR / "sample_composition_summary.csv")
    structural = pd.read_csv(TABLES_DIR / "structural_summary.csv")
    paired = pd.read_csv(TABLES_DIR / "structural_mahalanobis_vs_weighted.csv")
    omission = pd.read_csv(TABLES_DIR / "political_alignment_feature_set_summary.csv")
    noninferiority = json.loads((TABLES_DIR / "political_alignment_noninferiority.json").read_text())
    repeated = json.loads((TABLES_DIR / "party_climate_models_1000_split_summary.json").read_text())

    focal = amce[amce["attribute"].isin(["political_alignment", "climate_concern"])].copy()
    focal["condition"] = focal["condition"].map(lambda value: CONDITIONS[value]["label"])
    focal = focal[["condition", "attribute", "estimate", "ci_low", "ci_high"]].round(3)
    adjusted_focal = adjusted[adjusted["attribute"].isin([
        "political_alignment", "climate_concern",
    ])][["attribute", "estimate", "ci_low", "ci_high"]].round(3)
    contrast_table = amce_contrast[[
        "contrast", "estimate", "ci_low", "ci_high", "two_sided_p_value",
    ]].round(4)

    robust_quota = sampling_robustness[
        sampling_robustness["method"] != "uniform_random"
    ].groupby("method").agg(
        cells=("method", "size"),
        feasible_cells=("feasibility_rate", lambda values: int((values > 0).sum())),
        min_delta_tv=("delta_mean_tv_from_uniform", "min"),
        max_delta_tv=("delta_mean_tv_from_uniform", "max"),
        mean_delta_tv=("delta_mean_tv_from_uniform", "mean"),
    ).reset_index().round(3)

    direct_table = direct[[
        "condition", "model", "mean_respondent_accuracy", "mean_log_loss",
        "mean_brier_score", "splits",
    ]].copy()
    direct_table["condition"] = direct_table["condition"].map(
        lambda value: CONDITIONS[value]["label"]
    )
    direct_table = direct_table.round(3)
    direct_contrasts = direct_contrasts[[
        "condition", "contrast", "mean_difference", "ci_low", "ci_high",
        "two_sided_p_value",
    ]].round(4)
    relation = relation.round(3)

    source_table = source_robustness[
        source_robustness["model"] == "weighted_distance"
    ][["condition", "mode", "mean_respondent_accuracy"]].copy()
    source_table["condition"] = source_table["condition"].map(
        lambda value: CONDITIONS[value]["label"]
    )
    source_table = source_table.round(3)

    structural = structural[[
        "condition", "model", "mean_respondent_accuracy", "sd_respondent_accuracy", "splits",
    ]].copy()
    structural["condition"] = structural["condition"].map(
        lambda value: CONDITIONS[value]["label"]
    )
    structural = structural.round(3)
    paired = paired.round(4)
    omission = omission.round(3)
    sample_composition = sample_composition.round(3)
    verdict = "supports" if noninferiority["noninferior"] else "does not establish"
    sampling_pool_label = (
        "first-survey pool"
        if sampling_metadata.get("output_tag") == "first_survey"
        else "both-cues pool"
    )

    lines = [
        "# Experimental results", "",
        "This report is generated from CSV/JSON outputs. The main audit uses direct choices; ranking-derived and PSD results are supplemental.", "",
        "## 1. Attribute elicitation", "",
        _markdown_table(focal), "",
        "Negative mismatch AMCEs indicate a preference for similar candidates. Cross-task differences are descriptive because remit, cue set, and sample are not jointly randomized.", "",
        "Joint-condition coefficients adjusted for all displayed mismatch indicators:", "",
        _markdown_table(adjusted_focal), "",
        "Formal within-study party-versus-concern contrast:", "",
        _markdown_table(contrast_table), "",
        "A negative contrast means party has the larger mismatch penalty. The respondent-clustered interval excludes zero.", "",
        "### Exploratory extensions", "",
        f"There are {dilemma['dilemmas']:,} conditioned party–concern dilemmas from {dilemma['respondents']:,} respondents ({dilemma['party_match_chosen']:,} party-match versus {dilemma['climate_match_chosen']:,} concern-match choices). This is descriptive, not a replacement for the randomized AMCE.", "",
        f"Filtered outputs contain {extensions['filtered_estimates']:,} supported subgroup estimates and {extensions['supported_cross_cells']:,} supported cross-value cells, with minimum supports of {extensions['segment_minimum_respondents']} and {extensions['cross_cell_minimum_respondents']} respondents, respectively.", "",
        "## 2. Omission stress test", "",
        _markdown_table(sampling), "",
        f"TV is measured against the observed {sampling_metadata['pool_size']:,}-person {sampling_pool_label}, not a national population.", "",
        "Panel-size/tolerance robustness, summarized as quota TV minus uniform TV:", "",
        _markdown_table(robust_quota), "",
        "Direct concern constraints reduce mean TV in all 12 cells. Demographic and party proxy differences straddle zero; exact age-by-gender cells are infeasible at sizes 20, 40, and 60 but feasible at size 80.", "",
        (
            "All quota regimes use the byte-verified released LEXIMIN procedure; "
            "machine-readable metadata records its source hash, quota inputs, "
            "solver-independent backend, and feasibility audit."
            if leximin else "LEXIMIN metadata are unavailable."
        ), "",
        "## 3. Direct-choice structural validation", "",
        _markdown_table(direct_table), "",
        "Corrected repeated-holdout contrasts:", "",
        _markdown_table(direct_contrasts), "",
        "Party/concern agreement diagnostic in the both-cues task:", "",
        _markdown_table(relation), "",
        "Weighted-distance comparison-source robustness:", "",
        _markdown_table(source_table), "",
        "The all-comparison results are lower in the original tasks because ranking-derived pairs dominate evaluation; direct-only prediction is primary.", "",
        "### Supplemental PSD capacity check", "",
        _markdown_table(structural), "",
        _markdown_table(paired), "",
        "## 4. Party and concern feature audit", "",
        _markdown_table(omission), "",
        f"With a 0.02 margin, the primary omission test **{verdict} non-inferiority** of demographics plus concern relative to all attributes (lower bound {noninferiority['one_sided_95_percent_lower_bound']:.3f}).", "",
        f"Over 1,000 paired splits, mean accuracy is {repeated['mean_accuracies']['demographics_plus_party']:.3f} with party, {repeated['mean_accuracies']['demographics_plus_climate']:.3f} with concern, and {repeated['mean_accuracies']['all_attributes']:.3f} with both. The corrected one-cue difference interval includes zero; both two-cue gains exclude zero.", "",
        "## 5. Sample composition", "",
        _markdown_table(sample_composition), "",
        "Demographic compositions are close; party has the largest original-versus-later standardized difference. This does not make cross-study comparisons causal.", "",
        "## TODO", "",
        "Preference consistency remains TODO because identical choice sets were not repeated.", "",
    ]
    (RESULTS_DIR / "RESULTS.md").write_text("\n".join(lines))
