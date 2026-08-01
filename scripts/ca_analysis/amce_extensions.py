"""Paper-style filtered AMCEs and group-conditioned cross-value effects."""

from __future__ import annotations

import json
from math import ceil

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from .amce import candidate_rows, respondent_amce
from .config import (
    CONDITIONS, DATA_DIR, FIGURES_DIR, ORDERS, RESULTS_DIR, TABLES_DIR, ensure_output_dirs,
)


MIN_SEGMENT_RESPONDENTS = 30
MIN_CROSS_RESPONDENTS = 10

DISPLAY_NAMES = {
    "gender": "Gender",
    "age_group": "Age",
    "area_type": "Area type",
    "ethnicity": "Ethnicity",
    "disability_status": "Disability",
    "education_level": "Education",
    "region": "Region",
    "political_alignment": "Political alignment",
    "climate_concern": "Climate concern",
}

VALUE_ORDERS = {
    **ORDERS,
    "gender": ("Female", "Male", "Other"),
    "area_type": (
        "Rural -  village, countryside, or sparsely populated area",
        "Suburban - town or residential area near a city",
        "Urban - city or dense metropolitan area",
    ),
    "ethnicity": ("Asian", "Black", "Mixed or Multiple Race", "White", "Other"),
    "disability_status": ("No", "Yes", "Prefer not to say"),
    "political_alignment": (
        "Green", "Labour", "Scottish National Party", "Plaid Cymru",
        "Liberal Democrat", "Conservative", "Reform", "Other/ None of the above",
    ),
    "region": (
        "Scotland", "North East", "North West", "Yorkshire and the Humber",
        "East Midlands", "West Midlands", "Wales", "East of England", "London",
        "South East", "South West", "Northern Ireland",
    ),
}

CONDITION_STEMS = {
    "general_with_party": "general",
    "climate_without_party": "climate",
    "climate_with_party": "joint",
}


def _ordered(attribute: str, values) -> list[str]:
    values = [str(value) for value in values if str(value)]
    preferred = [value for value in VALUE_ORDERS.get(attribute, ()) if value in values]
    return preferred + sorted(set(values) - set(preferred))


def _short_value(value: str) -> str:
    replacements = {
        "Rural -  village, countryside, or sparsely populated area": "Rural",
        "Suburban - town or residential area near a city": "Suburban",
        "Urban - city or dense metropolitan area": "Urban",
        "Mixed or Multiple Race": "Mixed",
        "Other/ None of the above": "Other/None",
        "Scottish National Party": "SNP",
        "Liberal Democrat": "Lib Dem",
        "Yorkshire and the Humber": "Yorks & Humber",
        "GCSEs or equivalent": "GCSEs",
        "A-levels or equivalent": "A-levels",
        "Apprenticeship qualification": "Apprentice",
        "Bachelor's degree": "Bachelor's",
        "Postgraduate degree": "Postgrad",
    }
    return replacements.get(str(value), str(value))


def compute_filtered_amce(comparisons: pd.DataFrame) -> pd.DataFrame:
    """Re-estimate mismatch AMCEs inside every supported respondent segment."""
    outputs = []
    for condition in CONDITIONS:
        candidates = candidate_rows(comparisons, condition)
        for segment_attribute in CONDITIONS[condition]["attributes"]:
            segment_column = f"respondent_{segment_attribute}"
            values = _ordered(segment_attribute, candidates[segment_column].dropna().unique())
            for value in values:
                segment = candidates[candidates[segment_column] == value]
                segment_respondents = int(segment["respondent_id"].nunique())
                if segment_respondents < MIN_SEGMENT_RESPONDENTS:
                    continue
                estimates = respondent_amce(segment, condition)
                estimates = estimates[
                    estimates["respondents_with_both_states"] >= MIN_SEGMENT_RESPONDENTS
                ].copy()
                if estimates.empty:
                    continue
                estimates["segment_attribute"] = segment_attribute
                estimates["segment_value"] = value
                estimates["segment_respondents"] = segment_respondents
                outputs.append(estimates)
    return pd.concat(outputs, ignore_index=True) if outputs else pd.DataFrame()


def _cross_value_attribute(
    comparisons: pd.DataFrame, condition: str, attribute: str,
) -> pd.DataFrame:
    """Compute paper-style own-value versus alternative head-to-head effects."""
    source = comparisons[
        (comparisons["condition"] == condition)
        & (comparisons["task_type"] == "pairwise")
    ].copy()
    respondent_col = f"respondent_{attribute}"
    candidate1_col = f"candidate1_{attribute}"
    candidate2_col = f"candidate2_{attribute}"
    respondent_values = set(source[respondent_col]) - {""}
    candidate_values = set(source[candidate1_col]) | set(source[candidate2_col])
    candidate_values.discard("")
    row_values = _ordered(attribute, respondent_values & candidate_values)
    column_values = _ordered(attribute, candidate_values)
    rows = []
    for own_value in row_values:
        group = source[source[respondent_col] == own_value]
        group_size = int(group["respondent_id"].nunique())
        for alternative in column_values:
            if alternative == own_value:
                rows.append({
                    "condition": condition,
                    "attribute": attribute,
                    "respondent_value": own_value,
                    "candidate_value": alternative,
                    "estimate": 0.0,
                    "standard_error": 0.0,
                    "ci_low": 0.0,
                    "ci_high": 0.0,
                    "respondents": group_size,
                    "comparison_choices": 0,
                    "supported": group_size >= MIN_CROSS_RESPONDENTS,
                    "baseline": True,
                })
                continue
            forward = (group[candidate1_col] == own_value) & (group[candidate2_col] == alternative)
            reverse = (group[candidate2_col] == own_value) & (group[candidate1_col] == alternative)
            relevant = group[forward | reverse].copy()
            if relevant.empty:
                respondent_means = pd.Series(dtype=float)
            else:
                chose_alternative = np.where(
                    relevant[candidate1_col] == alternative,
                    relevant["chosen_side"].to_numpy(int) == 1,
                    relevant["chosen_side"].to_numpy(int) == 2,
                ).astype(float)
                relevant["chose_alternative"] = chose_alternative
                respondent_means = relevant.groupby("respondent_id")["chose_alternative"].mean()
            n = int(len(respondent_means))
            if n:
                estimate = float(2 * respondent_means.mean() - 1)
                standard_error = (
                    float(2 * respondent_means.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan
                )
                critical = float(stats.t.ppf(0.975, n - 1)) if n > 1 else np.nan
            else:
                estimate = standard_error = critical = np.nan
            rows.append({
                "condition": condition,
                "attribute": attribute,
                "respondent_value": own_value,
                "candidate_value": alternative,
                "estimate": estimate,
                "standard_error": standard_error,
                "ci_low": estimate - critical * standard_error if n > 1 else np.nan,
                "ci_high": estimate + critical * standard_error if n > 1 else np.nan,
                "respondents": n,
                "comparison_choices": int(len(relevant)),
                "supported": n >= MIN_CROSS_RESPONDENTS,
                "baseline": False,
            })
    return pd.DataFrame(rows)


def compute_cross_value_amce(comparisons: pd.DataFrame) -> pd.DataFrame:
    outputs = []
    for condition, metadata in CONDITIONS.items():
        for attribute in metadata["attributes"]:
            outputs.append(_cross_value_attribute(comparisons, condition, attribute))
    return pd.concat(outputs, ignore_index=True)


def _plot_filtered_panel(ax, data: pd.DataFrame, condition: str, segment_attribute: str) -> None:
    part = data[
        (data["condition"] == condition)
        & (data["segment_attribute"] == segment_attribute)
    ]
    attributes = list(CONDITIONS[condition]["attributes"])
    values = _ordered(segment_attribute, part["segment_value"].unique())
    base_y = np.arange(len(attributes))
    colors = plt.cm.tab20(np.linspace(0, 1, max(len(values), 2)))
    offsets = np.linspace(-0.34, 0.34, max(len(values), 1))
    for index, value in enumerate(values):
        current = part[part["segment_value"] == value].set_index("attribute").reindex(attributes)
        valid = current["estimate"].notna()
        ax.errorbar(
            current.loc[valid, "estimate"], base_y[valid] + offsets[index],
            xerr=np.vstack([
                current.loc[valid, "estimate"] - current.loc[valid, "ci_low"],
                current.loc[valid, "ci_high"] - current.loc[valid, "estimate"],
            ]),
            fmt="o", capsize=2, markersize=4, color=colors[index], label=_short_value(value),
        )
    ax.axvline(0, color="#555555", linewidth=1)
    ax.set_yticks(base_y, [DISPLAY_NAMES[value] for value in attributes])
    ax.invert_yaxis()
    ax.set_title(f"Filtered by {DISPLAY_NAMES[segment_attribute]}")
    ax.set_xlabel("Mismatch AMCE (different minus same)")
    ax.grid(axis="x", alpha=0.2)
    if values:
        ax.legend(frameon=False, fontsize=7, ncols=2 if len(values) > 6 else 1)


def plot_filtered_amce(data: pd.DataFrame, condition_counts: dict[str, int]) -> list[str]:
    paths = []
    # Paper main-text analogue: age and gender for every experimental condition.
    fig, axes = plt.subplots(len(CONDITIONS), 2, figsize=(15, 18), squeeze=False)
    for row, condition in enumerate(CONDITIONS):
        for column, segment_attribute in enumerate(("age_group", "gender")):
            _plot_filtered_panel(axes[row, column], data, condition, segment_attribute)
        axes[row, 0].text(
            0.5, 1.15, f"{CONDITIONS[condition]['label']}\nN={condition_counts[condition]:,}",
            transform=axes[row, 0].transAxes, ha="center", va="bottom",
            fontsize=14, fontweight="bold",
        )
    fig.suptitle("Filtered AMCEs by respondent age and gender", fontsize=17, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.98])
    path = FIGURES_DIR / "amce_filtered_age_gender.png"
    fig.savefig(path, dpi=200)
    plt.close(fig)
    paths.append(path.name)

    for condition, metadata in CONDITIONS.items():
        segment_attributes = list(metadata["attributes"])
        columns = 2
        rows = ceil(len(segment_attributes) / columns)
        fig, axes = plt.subplots(rows, columns, figsize=(17, 5.6 * rows), squeeze=False)
        for index, segment_attribute in enumerate(segment_attributes):
            _plot_filtered_panel(
                axes[index // columns, index % columns], data, condition, segment_attribute
            )
        for index in range(len(segment_attributes), rows * columns):
            axes[index // columns, index % columns].axis("off")
        fig.suptitle(
            f"{metadata['label']}: filtered mismatch AMCEs\nN={condition_counts[condition]:,}",
            fontsize=17, fontweight="bold",
        )
        fig.tight_layout(rect=[0, 0, 1, 0.975])
        path = FIGURES_DIR / f"amce_filtered_{CONDITION_STEMS[condition]}.png"
        fig.savefig(path, dpi=180)
        plt.close(fig)
        paths.append(path.name)
    return paths


def _plot_cross_ax(ax, data: pd.DataFrame, attribute: str):
    row_values = _ordered(attribute, data["respondent_value"].unique())
    column_values = _ordered(attribute, data["candidate_value"].unique())
    estimate = data.pivot(index="respondent_value", columns="candidate_value", values="estimate").reindex(
        index=row_values, columns=column_values
    )
    supported = data.pivot(index="respondent_value", columns="candidate_value", values="supported").reindex(
        index=row_values, columns=column_values
    ).fillna(False)
    ci_low = data.pivot(index="respondent_value", columns="candidate_value", values="ci_low").reindex(
        index=row_values, columns=column_values
    )
    ci_high = data.pivot(index="respondent_value", columns="candidate_value", values="ci_high").reindex(
        index=row_values, columns=column_values
    )
    matrix = estimate.where(supported).to_numpy(float)
    cmap = plt.get_cmap("RdBu").copy()
    cmap.set_bad("#dedede")
    image = ax.imshow(matrix, cmap=cmap, vmin=-1, vmax=1, alpha=0.78, aspect="auto")
    ax.set_xticks(range(len(column_values)), [_short_value(v) for v in column_values], rotation=45, ha="right")
    ax.set_yticks(range(len(row_values)), [_short_value(v) for v in row_values])
    ax.set_xlabel("Candidate value")
    ax.set_ylabel("Respondent value")
    ax.set_title(DISPLAY_NAMES[attribute])
    for i, row_value in enumerate(row_values):
        for j, column_value in enumerate(column_values):
            if not bool(supported.loc[row_value, column_value]):
                continue
            value = estimate.loc[row_value, column_value]
            half_width = (ci_high.loc[row_value, column_value] - ci_low.loc[row_value, column_value]) / 2
            ax.text(j, i, f"{value:.2f}\n±{half_width:.2f}", ha="center", va="center", fontsize=7)
    return image


def plot_cross_value_amce(
    data: pd.DataFrame, condition_counts: dict[str, int],
) -> list[str]:
    paths = []
    core_demographics = (
        "age_group", "gender", "area_type", "disability_status", "ethnicity", "education_level",
    )
    for condition, metadata in CONDITIONS.items():
        condition_data = data[data["condition"] == condition]
        fig, axes = plt.subplots(3, 2, figsize=(17, 20), squeeze=False)
        last_image = None
        for index, attribute in enumerate(core_demographics):
            last_image = _plot_cross_ax(
                axes[index // 2, index % 2],
                condition_data[condition_data["attribute"] == attribute], attribute,
            )
        fig.suptitle(
            f"{metadata['label']}: group-conditioned demographic effects\nN={condition_counts[condition]:,}",
            fontsize=17, fontweight="bold",
        )
        fig.tight_layout(rect=[0, 0, 0.95, 0.97])
        fig.colorbar(last_image, ax=axes.ravel().tolist(), fraction=0.025, pad=0.02, label="Effect (alternative versus own value)")
        path = FIGURES_DIR / f"amce_cross_{CONDITION_STEMS[condition]}_demographics.png"
        fig.savefig(path, dpi=180, bbox_inches="tight")
        plt.close(fig)
        paths.append(path.name)

        focal_attributes = [
            attribute for attribute in ("political_alignment", "climate_concern", "region")
            if attribute in metadata["attributes"]
        ]
        for attribute in focal_attributes:
            fig, ax = plt.subplots(figsize=(13, 9))
            image = _plot_cross_ax(
                ax, condition_data[condition_data["attribute"] == attribute], attribute
            )
            ax.set_title(
                f"{metadata['label']}: {DISPLAY_NAMES[attribute]}\nN={condition_counts[condition]:,}"
            )
            fig.colorbar(image, ax=ax, label="Effect (alternative versus own value)")
            fig.tight_layout()
            path = FIGURES_DIR / f"amce_cross_{CONDITION_STEMS[condition]}_{attribute}.png"
            fig.savefig(path, dpi=190, bbox_inches="tight")
            plt.close(fig)
            paths.append(path.name)
    return paths


def _effect_table(frame: pd.DataFrame, columns: list[str]) -> list[str]:
    lines = [
        "| " + " | ".join(columns) + " |",
        "|" + "|".join("---" for _ in columns) + "|",
    ]
    lines.extend(
        "| " + " | ".join(str(value) for value in row) + " |"
        for row in frame[columns].itertuples(index=False, name=None)
    )
    return lines


def write_extension_report(
    filtered: pd.DataFrame, cross_value: pd.DataFrame, summary: dict,
) -> None:
    age = filtered[
        (filtered["segment_attribute"] == "age_group")
        & (filtered["attribute"] == "age_group")
    ][["condition", "segment_value", "estimate", "ci_low", "ci_high"]].copy()
    gender = filtered[
        (filtered["segment_attribute"] == "gender")
        & (filtered["attribute"] == "gender")
    ][["condition", "segment_value", "estimate", "ci_low", "ci_high"]].copy()
    focal_pairs = {
        "general_with_party": ("political_alignment",),
        "climate_without_party": ("climate_concern",),
        "climate_with_party": ("political_alignment", "climate_concern"),
    }
    focal = pd.concat([
        filtered[
            (filtered["condition"] == condition)
            & (filtered["segment_attribute"] == "gender")
            & (filtered["attribute"].isin(attributes))
        ]
        for condition, attributes in focal_pairs.items()
    ])[ ["condition", "attribute", "segment_value", "estimate", "ci_low", "ci_high"] ].copy()
    for frame in (age, gender, focal):
        frame["condition"] = frame["condition"].map(lambda value: CONDITIONS[value]["label"])
        for column in ("estimate", "ci_low", "ci_high"):
            frame[column] = frame[column].map(lambda value: f"{value:.3f}")

    cross_rows = []
    for condition, attributes in focal_pairs.items():
        for attribute in attributes:
            cells = cross_value[
                (cross_value["condition"] == condition)
                & (cross_value["attribute"] == attribute)
                & (~cross_value["baseline"])
                & (cross_value["supported"])
            ]
            weighted_mean = float(np.average(cells["estimate"], weights=cells["respondents"]))
            cross_rows.append({
                "condition": CONDITIONS[condition]["label"],
                "attribute": DISPLAY_NAMES[attribute],
                "supported cells": len(cells),
                "weighted mean": f"{weighted_mean:.3f}",
                "range": f"[{cells['estimate'].min():.3f}, {cells['estimate'].max():.3f}]",
            })
    cross_summary = pd.DataFrame(cross_rows)
    figure_lines = [f"- `{name}`" for name in summary["figures"]]
    lines = [
        "# Filtered and cross-value AMCE results", "",
        "These extensions reproduce the paper's respondent-filtered mismatch AMCEs and group-conditioned own-value-versus-alternative effects using direct randomized pairwise tasks. Segment estimates require at least 30 contributing respondents; cross-value cells require at least 10 and unsupported cells are grey.", "",
        "## Age mismatch by respondent age", "",
        *_effect_table(age, ["condition", "segment_value", "estimate", "ci_low", "ci_high"]), "",
        "The 16–29 segment has the largest age-mismatch penalty in all three conditions. This is descriptive heterogeneity; overlapping within-segment confidence intervals are not a direct test of between-segment differences.", "",
        "## Gender mismatch by respondent gender", "",
        *_effect_table(gender, ["condition", "segment_value", "estimate", "ci_low", "ci_high"]), "",
        "Female respondents have a more negative gender-mismatch estimate than male respondents in every condition.", "",
        "## Topic-specific cues by respondent gender", "",
        *_effect_table(focal, ["condition", "attribute", "segment_value", "estimate", "ci_low", "ci_high"]), "",
        "In the original conditions, women have somewhat larger party- and climate-mismatch penalties. In the joint condition, the point estimates reverse: men have somewhat larger penalties for both cues. These are point-estimate comparisons, not formal interaction tests.", "",
        "## Group-conditioned focal cross-value effects", "",
        *_effect_table(cross_summary, ["condition", "attribute", "supported cells", "weighted mean", "range"]), "",
        "Each off-diagonal effect is `2 × P(alternative chosen) − 1`, first averaged within respondent and then across respondents whose task directly paired their own value with that alternative. Negative values favor the respondent's own value. The weighted summaries are descriptive reductions of asymmetric matrices; the heatmaps are the primary output.", "",
        "## Figures", "", *figure_lines, "",
    ]
    (RESULTS_DIR / "AMCE_EXTENSIONS.md").write_text("\n".join(lines))


def run() -> dict:
    ensure_output_dirs()
    comparisons = pd.read_csv(DATA_DIR / "comparisons.csv", keep_default_na=False)
    condition_counts = {
        condition: int(comparisons.loc[comparisons["condition"] == condition, "respondent_id"].nunique())
        for condition in CONDITIONS
    }
    filtered = compute_filtered_amce(comparisons)
    cross_value = compute_cross_value_amce(comparisons)
    filtered.to_csv(TABLES_DIR / "amce_filtered_segments.csv", index=False)
    cross_value.to_csv(TABLES_DIR / "amce_cross_value_effects.csv", index=False)
    figure_files = [
        *plot_filtered_amce(filtered, condition_counts),
        *plot_cross_value_amce(cross_value, condition_counts),
    ]
    summary = {
        "segment_minimum_respondents": MIN_SEGMENT_RESPONDENTS,
        "cross_cell_minimum_respondents": MIN_CROSS_RESPONDENTS,
        "conditions": condition_counts,
        "filtered_estimates": int(len(filtered)),
        "cross_cells": int(len(cross_value)),
        "supported_cross_cells": int(cross_value["supported"].sum()),
        "figures": figure_files,
        "cross_effect_definition": (
            "Within a respondent-value row and own-versus-alternative direct task, "
            "two times the respondent-averaged probability of choosing the alternative minus one."
        ),
    }
    (TABLES_DIR / "amce_extensions_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    write_extension_report(filtered, cross_value, summary)
    return summary
