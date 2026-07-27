#!/usr/bin/env python3
"""Exploratory pooled AMCE analysis across Surveys 1 and 2.

This analysis deliberately pools the three direct-choice task environments and
keeps only the seven demographic attributes shared by every environment. Survey
1 respondent IDs remain linked across its general-purpose and climate-focused
tasks. Survey 2 IDs receive a separate prefix to prevent pseudonym collisions.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault(
    "MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "citizens-assemblies-matplotlib")
)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats


ANALYSIS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from ca_analysis.amce import candidate_rows  # noqa: E402
from ca_analysis.amce_extensions import VALUE_ORDERS  # noqa: E402
from ca_analysis.config import CONDITIONS, DATA_DIR, DEMOGRAPHIC_ATTRIBUTES  # noqa: E402


SURVEY_BY_CONDITION = {
    "general_with_party": "survey_1",
    "climate_without_party": "survey_1",
    "climate_with_party": "survey_2",
}

MIN_SEGMENT_RESPONDENTS = 30


def ordered_values(attribute: str, values) -> list[str]:
    """Return observed values in the ordering used by the main analysis."""
    observed = [str(value) for value in values if str(value)]
    preferred = [value for value in VALUE_ORDERS.get(attribute, ()) if value in observed]
    return preferred + sorted(set(observed) - set(preferred))


def short_value(value: str) -> str:
    """Shorten long category labels for figure legends."""
    replacements = {
        "Rural -  village, countryside, or sparsely populated area": "Rural",
        "Suburban - town or residential area near a city": "Suburban",
        "Urban - city or dense metropolitan area": "Urban",
        "Mixed or Multiple Race": "Mixed",
        "Yorkshire and the Humber": "Yorks & Humber",
        "Apprenticeship qualification": "Apprentice",
        "Bachelor's degree": "Bachelor's",
        "Postgraduate degree": "Postgrad",
    }
    return replacements.get(str(value), str(value))


def build_pooled_candidate_rows(comparisons: pd.DataFrame) -> pd.DataFrame:
    """Create harmonized candidate rows from all direct pairwise choices."""
    parts: list[pd.DataFrame] = []
    mismatch_columns = [f"mismatch_{attribute}" for attribute in DEMOGRAPHIC_ATTRIBUTES]
    respondent_columns = [f"respondent_{attribute}" for attribute in DEMOGRAPHIC_ATTRIBUTES]

    for condition in CONDITIONS:
        survey = SURVEY_BY_CONDITION[condition]
        part = candidate_rows(comparisons, condition)
        part["source_respondent_id"] = part["respondent_id"].astype(str)
        part["respondent_id"] = survey + "::" + part["source_respondent_id"]
        part["survey"] = survey
        parts.append(part[
            [
                "survey", "condition", "respondent_id", "source_respondent_id",
                "task_index", "chosen", *mismatch_columns, *respondent_columns,
            ]
        ])

    pooled = pd.concat(parts, ignore_index=True)
    if pooled[mismatch_columns].isna().any().any():
        raise ValueError("A shared demographic mismatch indicator is missing")

    task_groups = pooled.groupby(
        ["survey", "condition", "respondent_id", "task_index"], sort=False
    )["chosen"]
    if not (task_groups.size() == 2).all():
        raise ValueError("Each pairwise task must contribute exactly two candidate rows")
    if not np.allclose(task_groups.sum().to_numpy(float), 1.0):
        raise ValueError("Each pairwise task must have exactly one selected candidate")
    return pooled


def input_counts(pooled: pd.DataFrame) -> pd.DataFrame:
    """Count respondents, choices, candidate rows, and selections by task."""
    rows = []
    for (survey, condition), part in pooled.groupby(["survey", "condition"], sort=False):
        rows.append({
            "survey": survey,
            "condition": condition,
            "condition_label": CONDITIONS[condition]["label"],
            "respondents": int(part["respondent_id"].nunique()),
            "pairwise_choices": int(len(part) // 2),
            "candidate_rows": int(len(part)),
            "selected_candidate_rows": int(part["chosen"].sum()),
        })
    return pd.DataFrame(rows)


def selection_counts(pooled: pd.DataFrame) -> pd.DataFrame:
    """Count selected and non-selected profiles by match state and attribute."""
    rows = []
    for attribute in DEMOGRAPHIC_ATTRIBUTES:
        column = f"mismatch_{attribute}"
        for mismatch, state in ((0.0, "match"), (1.0, "mismatch")):
            part = pooled[pooled[column] == mismatch]
            selected = int(part["chosen"].sum())
            candidate_count = int(len(part))
            rows.append({
                "attribute": attribute,
                "match_state": state,
                "candidate_rows": candidate_count,
                "selected_count": selected,
                "not_selected_count": candidate_count - selected,
                "selection_rate": selected / candidate_count if candidate_count else np.nan,
            })
    return pd.DataFrame(rows)


def pooled_respondent_amce(
    pooled: pd.DataFrame, counts: pd.DataFrame,
) -> pd.DataFrame:
    """Estimate equal-respondent-weighted pooled mismatch AMCEs.

    For each attribute and respondent, the estimator subtracts the selection
    rate among matching candidate rows from the rate among mismatching rows.
    The reported AMCE is the mean respondent-level difference. Its standard
    error and t confidence interval therefore use respondents as independent
    units, consistent with the primary analysis.
    """
    count_lookup = counts.set_index(["attribute", "match_state"])
    rows = []
    for attribute in DEMOGRAPHIC_ATTRIBUTES:
        column = f"mismatch_{attribute}"
        mismatch = (
            pooled[pooled[column] == 1]
            .groupby("respondent_id")["chosen"]
            .mean()
            .rename("mismatch_rate")
        )
        match = (
            pooled[pooled[column] == 0]
            .groupby("respondent_id")["chosen"]
            .mean()
            .rename("match_rate")
        )
        effects = mismatch.to_frame().join(match, how="inner")
        values = effects["mismatch_rate"] - effects["match_rate"]
        n = int(len(values))
        estimate = float(values.mean()) if n else np.nan
        standard_error = float(values.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan
        degrees_freedom = n - 1
        critical = float(stats.t.ppf(0.975, degrees_freedom)) if n > 1 else np.nan
        t_statistic = estimate / standard_error if n > 1 and standard_error > 0 else np.nan
        p_value = (
            float(2 * stats.t.sf(abs(t_statistic), degrees_freedom))
            if n > 1 else np.nan
        )
        match_counts = count_lookup.loc[(attribute, "match")]
        mismatch_counts = count_lookup.loc[(attribute, "mismatch")]
        rows.append({
            "attribute": attribute,
            "estimate": estimate,
            "standard_error": standard_error,
            "ci_low": estimate - critical * standard_error if n > 1 else np.nan,
            "ci_high": estimate + critical * standard_error if n > 1 else np.nan,
            "t_statistic": t_statistic,
            "degrees_freedom": degrees_freedom,
            "two_sided_p_value": p_value,
            "respondents_with_both_states": n,
            "candidate_rows_match": int(match_counts["candidate_rows"]),
            "candidate_rows_mismatch": int(mismatch_counts["candidate_rows"]),
            "selected_match": int(match_counts["selected_count"]),
            "selected_mismatch": int(mismatch_counts["selected_count"]),
            "selection_rate_match": float(match_counts["selection_rate"]),
            "selection_rate_mismatch": float(mismatch_counts["selection_rate"]),
            "method": "pooled_respondent_mean_difference",
        })
    return pd.DataFrame(rows)


def filtered_segment_counts(pooled: pd.DataFrame) -> pd.DataFrame:
    """Count unique pooled respondents in every demographic segment."""
    rows = []
    for segment_attribute in DEMOGRAPHIC_ATTRIBUTES:
        column = f"respondent_{segment_attribute}"
        for value in ordered_values(segment_attribute, pooled[column].unique()):
            respondents = int(
                pooled.loc[pooled[column] == value, "respondent_id"].nunique()
            )
            rows.append({
                "segment_attribute": segment_attribute,
                "segment_value": value,
                "segment_respondents": respondents,
                "passes_minimum_support": respondents >= MIN_SEGMENT_RESPONDENTS,
            })
    return pd.DataFrame(rows)


def compute_filtered_amce(pooled: pd.DataFrame) -> pd.DataFrame:
    """Re-estimate every shared demographic AMCE inside supported subgroups."""
    outputs = []
    for segment_attribute in DEMOGRAPHIC_ATTRIBUTES:
        column = f"respondent_{segment_attribute}"
        for value in ordered_values(segment_attribute, pooled[column].unique()):
            segment = pooled[pooled[column] == value]
            segment_respondents = int(segment["respondent_id"].nunique())
            if segment_respondents < MIN_SEGMENT_RESPONDENTS:
                continue
            estimates = pooled_respondent_amce(segment, selection_counts(segment))
            estimates = estimates[
                estimates["respondents_with_both_states"] >= MIN_SEGMENT_RESPONDENTS
            ].copy()
            if estimates.empty:
                continue
            estimates["segment_attribute"] = segment_attribute
            estimates["segment_value"] = value
            estimates["segment_respondents"] = segment_respondents
            estimates["minimum_segment_respondents"] = MIN_SEGMENT_RESPONDENTS
            estimates["method"] = "filtered_pooled_respondent_mean_difference"
            outputs.append(estimates)
    return pd.concat(outputs, ignore_index=True) if outputs else pd.DataFrame()


def plot_filtered_results(
    results: pd.DataFrame, respondents: int, output_dir: Path,
) -> list[str]:
    """Create one forest plot for every demographic filtering dimension."""
    paths = []
    attributes = list(DEMOGRAPHIC_ATTRIBUTES)
    base_y = np.arange(len(attributes))
    for segment_attribute in DEMOGRAPHIC_ATTRIBUTES:
        part = results[results["segment_attribute"] == segment_attribute]
        values = ordered_values(segment_attribute, part["segment_value"].unique())
        colors = plt.cm.tab20(np.linspace(0, 1, max(len(values), 2)))
        offsets = np.linspace(-0.34, 0.34, max(len(values), 1))
        width = 10.5 if len(values) > 6 else 8.8
        fig, ax = plt.subplots(figsize=(width, 6.2))
        for index, value in enumerate(values):
            current = (
                part[part["segment_value"] == value]
                .set_index("attribute")
                .reindex(attributes)
            )
            valid = current["estimate"].notna()
            ax.errorbar(
                current.loc[valid, "estimate"],
                base_y[valid] + offsets[index],
                xerr=np.vstack([
                    current.loc[valid, "estimate"] - current.loc[valid, "ci_low"],
                    current.loc[valid, "ci_high"] - current.loc[valid, "estimate"],
                ]),
                fmt="o",
                capsize=2,
                markersize=4,
                color=colors[index],
                label=short_value(value),
            )
        ax.axvline(0, color="#555555", linewidth=1)
        ax.set_yticks(base_y, [value.replace("_", " ") for value in attributes])
        ax.invert_yaxis()
        ax.set_xlabel("Filtered pooled mismatch AMCE (different minus same)")
        ax.set_title(
            f"Pooled AMCEs filtered by respondent {segment_attribute.replace('_', ' ')}\n"
            f"Surveys 1 and 2; N={respondents:,}; supported groups have N≥{MIN_SEGMENT_RESPONDENTS}"
        )
        ax.grid(axis="x", alpha=0.2)
        if values:
            ax.legend(
                frameon=False,
                fontsize=7,
                ncols=3 if len(values) > 6 else (2 if len(values) > 3 else 1),
                loc="upper center",
                bbox_to_anchor=(0.5, -0.14),
            )
        fig.tight_layout()
        filename = f"filtered_amce_by_{segment_attribute}.png"
        fig.savefig(output_dir / filename, dpi=190, bbox_inches="tight")
        plt.close(fig)
        paths.append(filename)
    return paths


def plot_results(results: pd.DataFrame, respondents: int, output_path: Path) -> None:
    """Plot pooled demographic mismatch AMCEs and 95% confidence intervals."""
    display = results.sort_values("estimate", ascending=True).reset_index(drop=True)
    y = np.arange(len(display))
    fig, ax = plt.subplots(figsize=(8.2, 5.2))
    ax.errorbar(
        display["estimate"],
        y,
        xerr=np.vstack([
            display["estimate"] - display["ci_low"],
            display["ci_high"] - display["estimate"],
        ]),
        fmt="o",
        capsize=3,
        color="#2369a2",
        ecolor="#8ab6d6",
    )
    ax.axvline(0, color="#555555", linewidth=1)
    ax.set_yticks(y, [value.replace("_", " ") for value in display["attribute"]])
    ax.set_xlabel("Pooled mismatch AMCE (different minus same)")
    ax.set_title(
        "Pooled demographic effects across Surveys 1 and 2\n"
        f"Direct pairwise choices; N={respondents:,} unique respondents"
    )
    ax.grid(axis="x", alpha=0.2)
    fig.tight_layout()
    fig.savefig(output_path, dpi=200)
    plt.close(fig)


def write_results_markdown(
    results: pd.DataFrame,
    counts: pd.DataFrame,
    summary: dict[str, object],
    output_path: Path,
) -> None:
    """Write a concise, self-contained interpretation of the exploratory test."""
    lines = [
        "# Pooled Cross-Survey Demographic AMCE",
        "",
        "This exploratory analysis combines all direct pairwise choices from Survey 1 "
        "and Survey 2, then removes political alignment and climate concern. The seven "
        "remaining shared attributes are gender, age group, area type, ethnicity, "
        "disability status, education level, and region.",
        "",
        f"The pooled data contain **{summary['respondents']:,} unique respondents**, "
        f"**{summary['pairwise_choices']:,} pairwise choices**, and "
        f"**{summary['candidate_rows']:,} candidate-profile rows**. Survey 1 respondents "
        "remain linked across its general-purpose and climate-focused tasks; Survey 2 "
        "respondent identifiers are namespaced separately.",
        "",
        "## Method",
        "",
        "For each respondent and attribute, we compute the selection rate among "
        "mismatching candidate profiles minus the selection rate among matching profiles. "
        "The pooled AMCE is the mean of these respondent-level differences. Confidence "
        "intervals use a t distribution over respondents, matching the primary AMCE "
        "analysis. Only direct pairwise choices are used.",
        "",
        "## Estimates",
        "",
        "| Attribute | AMCE | 95% CI | Selected match | Selected mismatch |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in results.sort_values("estimate").itertuples(index=False):
        lines.append(
            f"| {row.attribute.replace('_', ' ').title()} | {row.estimate:.3f} | "
            f"[{row.ci_low:.3f}, {row.ci_high:.3f}] | "
            f"{row.selected_match:,} | {row.selected_mismatch:,} |"
        )
    lines.extend([
        "",
        "The raw selected-profile counts should not be interpreted without their candidate-"
        "row denominators; match and mismatch states need not occur exactly equally. The CSV "
        "count table reports both denominators and selection rates.",
        "",
        "## Interpretation boundary",
        "",
        "This is not an estimate of the causal effect of changing assembly context. It is a "
        "pooled average over three different task environments and two samples. Because "
        "profile match states were randomized within each task, the estimate is still "
        "meaningful as an exploratory average effect over this observed mixture, but it "
        "should not replace the condition-specific AMCEs in the main analysis.",
        "",
    ])
    output_path.write_text("\n".join(lines))


def write_filtered_markdown(
    filtered: pd.DataFrame,
    segment_counts: pd.DataFrame,
    summary: dict[str, object],
    output_path: Path,
) -> None:
    """Document the subgroup-filtered exploratory estimates."""
    own_attribute = filtered[
        filtered["attribute"] == filtered["segment_attribute"]
    ].copy()
    lines = [
        "# Filtered Pooled Demographic AMCEs",
        "",
        "This extension filters the pooled Survey 1 and Survey 2 direct-choice data "
        "by each shared respondent demographic and re-estimates all seven demographic "
        "mismatch AMCEs within every supported subgroup. Political alignment and climate "
        "concern are excluded both as estimated attributes and as filters.",
        "",
        f"A subgroup must contain at least **{MIN_SEGMENT_RESPONDENTS} respondents**, and "
        "an individual estimate is retained only when at least that many respondents "
        "contribute both match and mismatch observations. The full pooled sample contains "
        f"**{summary['respondents']:,} unique respondents**.",
        "",
        "## Own-attribute effects",
        "",
        "The table below isolates the most direct filtered comparison: age mismatch among "
        "each age group, gender mismatch within each gender group, and analogously for the "
        "other demographic filters. The complete CSV also contains every cross-attribute "
        "estimate within each subgroup.",
        "",
        "| Filter | Respondent group | Group N | AMCE | 95% CI |",
        "|---|---|---:|---:|---:|",
    ]
    for segment_attribute in DEMOGRAPHIC_ATTRIBUTES:
        part = own_attribute[own_attribute["segment_attribute"] == segment_attribute]
        order = ordered_values(segment_attribute, part["segment_value"].unique())
        part = part.assign(
            _order=part["segment_value"].map({value: index for index, value in enumerate(order)})
        ).sort_values("_order")
        for row in part.itertuples(index=False):
            lines.append(
                f"| {segment_attribute.replace('_', ' ').title()} | {row.segment_value} | "
                f"{row.segment_respondents:,} | {row.estimate:.3f} | "
                f"[{row.ci_low:.3f}, {row.ci_high:.3f}] |"
            )
    entirely_negative = int((filtered["ci_high"] < 0).sum())
    includes_zero = int(
        ((filtered["ci_low"] <= 0) & (filtered["ci_high"] >= 0)).sum()
    )
    entirely_positive = int((filtered["ci_low"] > 0).sum())
    lines.extend([
        "",
        "## Across all filtered estimates",
        "",
        f"Of the **{len(filtered)}** retained subgroup-by-attribute estimates, "
        f"**{entirely_negative}** have 95% intervals entirely below zero, "
        f"**{includes_zero}** include zero, and **{entirely_positive}** have intervals "
        "entirely above zero. These counts summarize estimate precision and are not a "
        "multiple-testing-adjusted discovery analysis.",
    ])
    omitted = segment_counts[~segment_counts["passes_minimum_support"]]
    supported_pairs = set(zip(
        segment_counts.loc[
            segment_counts["passes_minimum_support"], "segment_attribute"
        ],
        segment_counts.loc[
            segment_counts["passes_minimum_support"], "segment_value"
        ],
    ))
    own_effect_pairs = set(zip(
        own_attribute["segment_attribute"], own_attribute["segment_value"]
    ))
    unsupported_own_effects = sorted(supported_pairs - own_effect_pairs)
    lines.extend([
        "",
        "## Unsupported groups",
        "",
    ])
    if omitted.empty:
        lines.append("Every observed subgroup passed the support threshold.")
    else:
        omitted_text = "; ".join(
            f"{row.segment_attribute.replace('_', ' ')}={row.segment_value} "
            f"(N={row.segment_respondents})"
            for row in omitted.itertuples(index=False)
        )
        lines.append(f"The following groups were not estimated: {omitted_text}.")
    if unsupported_own_effects:
        missing_text = "; ".join(
            f"{attribute.replace('_', ' ')}={value}"
            for attribute, value in unsupported_own_effects
        )
        lines.extend([
            "",
            "Some supported respondent groups lack an own-attribute AMCE because the "
            "candidate design did not provide both match states. This applies to "
            f"{missing_text}. In particular, `Prefer not to say` was not a displayed "
            "candidate disability level, so a disability match effect is not identified "
            "for that respondent group.",
        ])
    lines.extend([
        "",
        "## Interpretation boundary",
        "",
        "These are descriptive subgroup estimates, not formal interaction tests. "
        "Differences between point estimates—or between overlapping confidence intervals—"
        "do not by themselves establish that subgroup effects differ. Pooling also averages "
        "over three task environments and two samples, so the condition-specific AMCEs "
        "remain the primary analysis.",
        "",
    ])
    output_path.write_text("\n".join(lines))


def run(comparisons_path: Path, output_dir: Path) -> dict[str, object]:
    """Run the pooled analysis and write all artifacts."""
    output_dir.mkdir(parents=True, exist_ok=True)
    comparisons = pd.read_csv(comparisons_path, keep_default_na=False)
    pooled = build_pooled_candidate_rows(comparisons)
    by_condition = input_counts(pooled)
    counts = selection_counts(pooled)
    results = pooled_respondent_amce(pooled, counts)
    segment_counts = filtered_segment_counts(pooled)
    filtered = compute_filtered_amce(pooled)

    summary: dict[str, object] = {
        "surveys": int(pooled["survey"].nunique()),
        "conditions": int(pooled["condition"].nunique()),
        "respondents": int(pooled["respondent_id"].nunique()),
        "respondents_by_survey": {
            key: int(value)
            for key, value in pooled.groupby("survey")["respondent_id"].nunique().items()
        },
        "pairwise_choices": int(len(pooled) // 2),
        "candidate_rows": int(len(pooled)),
        "selected_candidate_rows": int(pooled["chosen"].sum()),
        "attributes": list(DEMOGRAPHIC_ATTRIBUTES),
        "excluded_attributes": ["political_alignment", "climate_concern"],
        "estimator": "equal-respondent pooled mismatch-minus-match mean difference",
        "inference_unit": "respondent, namespaced by survey",
        "filtered_analysis": {
            "filter_attributes": list(DEMOGRAPHIC_ATTRIBUTES),
            "minimum_segment_respondents": MIN_SEGMENT_RESPONDENTS,
            "retained_estimates": int(len(filtered)),
            "retained_segments": int(
                filtered[["segment_attribute", "segment_value"]].drop_duplicates().shape[0]
            ),
        },
    }

    by_condition.to_csv(output_dir / "input_counts_by_condition.csv", index=False)
    counts.to_csv(output_dir / "selection_counts_by_attribute.csv", index=False)
    results.to_csv(output_dir / "pooled_demographic_amce.csv", index=False)
    segment_counts.to_csv(output_dir / "filtered_segment_counts.csv", index=False)
    filtered.to_csv(output_dir / "filtered_demographic_amce.csv", index=False)
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    plot_results(results, int(summary["respondents"]), output_dir / "pooled_demographic_amce.png")
    filtered_figures = plot_filtered_results(filtered, int(summary["respondents"]), output_dir)
    summary["filtered_analysis"]["figures"] = filtered_figures
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    write_results_markdown(results, counts, summary, output_dir / "RESULTS.md")
    write_filtered_markdown(
        filtered, segment_counts, summary, output_dir / "FILTERED_RESULTS.md"
    )
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--comparisons",
        type=Path,
        default=DATA_DIR / "comparisons.csv",
        help="Clean comparison table produced by the main pipeline.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "results",
        help="Directory for pooled AMCE tables, figure, and report.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    print(json.dumps(run(arguments.comparisons, arguments.output_dir), indent=2))
