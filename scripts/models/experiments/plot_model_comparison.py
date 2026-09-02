"""Consolidate selected model results and draw the predictive-model figure."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

from ca_analysis.config import FIGURES_DIR, MODEL_RESULTS_DIR, TABLES_DIR

SUMMARY_SOURCES = {
    "attribute_match_count": MODEL_RESULTS_DIR / "attribute_match_count" / "summary.csv",
    "focal_cue": MODEL_RESULTS_DIR / "focal_cue" / "summary.csv",
    "amce_matching_tree": MODEL_RESULTS_DIR / "amce_ordered_tree" / "summary.csv",
    "weighted_l1": MODEL_RESULTS_DIR / "weighted_l1" / "summary.csv",
    "weighted_l2": MODEL_RESULTS_DIR / "weighted_l2" / "summary.csv",
    "conditional_bt": MODEL_RESULTS_DIR / "conditional_bt" / "summary.csv",
}

SPLIT_SOURCES = {
    "attribute_match_count": (
        MODEL_RESULTS_DIR / "attribute_match_count" / "split_metrics.csv"
    ),
    "focal_cue": MODEL_RESULTS_DIR / "focal_cue" / "split_metrics.csv",
    "amce_matching_tree": (
        MODEL_RESULTS_DIR / "amce_ordered_tree" / "split_metrics.csv"
    ),
    "weighted_l1": MODEL_RESULTS_DIR / "weighted_l1" / "split_metrics.csv",
    "weighted_l2": MODEL_RESULTS_DIR / "weighted_l2" / "split_metrics.csv",
    "conditional_bt": MODEL_RESULTS_DIR / "conditional_bt" / "split_metrics.csv",
}

MODEL_ORDER = (
    "attribute_match_count",
    "climate_match_else_random",
    "amce_matching_tree",
    "weighted_l1",
    "conditional_bt",
)
MODEL_LABELS = {
    "attribute_match_count": "Match\ncount",
    "climate_match_else_random": "Climate\ncue",
    "party_match_else_random": "Party\ncue",
    "amce_matching_tree": "AMCE\ntree",
    "weighted_l1": "Weighted\nL1",
    "weighted_l2": "Weighted\nL2",
    "conditional_bt": "Conditional\nBT",
}
MODEL_COLORS = {
    "attribute_match_count": "#9CA3AF",
    "climate_match_else_random": "#6B7280",
    "party_match_else_random": "#6B7280",
    "amce_matching_tree": "#4E79A7",
    "weighted_l1": "#0F766E",
    "weighted_l2": "#14B8A6",
    "conditional_bt": "#C2413B",
}

APPENDIX_SCENARIOS = (
    (
        "climate",
        "Climate Assembly, concern only",
        "climate_match_else_random",
    ),
    ("general", "General Assembly", "party_match_else_random"),
    (
        "climate_with_party",
        "Climate Assembly, both cues",
        "party_match_else_random",
    ),
)


def _scenario_results(
    summary: pd.DataFrame,
    scenario: str,
    cue_model: str,
) -> tuple[pd.DataFrame, tuple[str, ...]]:
    model_order = (
        "attribute_match_count",
        cue_model,
        "amce_matching_tree",
        "weighted_l1",
        "weighted_l2",
        "conditional_bt",
    )
    task = summary[
        (summary["scenario"] == scenario)
        & summary["model"].isin(model_order)
    ].set_index("model")
    missing = set(model_order) - set(task.index)
    if missing:
        raise ValueError(f"Missing {scenario} results: {sorted(missing)}")
    return task.loc[list(model_order)], model_order


def _load_figure_summary() -> pd.DataFrame:
    """Combine the six paper-facing model families into one registry."""
    parts: list[pd.DataFrame] = []
    for model, path in SUMMARY_SOURCES.items():
        part = pd.read_csv(path).copy()
        if model == "focal_cue":
            pass  # This file already contains party- and concern-cue rows.
        else:
            part["model"] = model
        parts.append(part)
    combined = pd.concat(parts, ignore_index=True, sort=False)
    duplicates = combined.duplicated(["scenario", "model"], keep=False)
    if duplicates.any():
        repeated = combined.loc[duplicates, ["scenario", "model"]]
        raise ValueError(
            f"Duplicate figure results: {repeated.to_dict('records')}"
        )
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    combined.to_csv(TABLES_DIR / "predictive_model_summary.csv", index=False)
    return combined


def _load_figure_splits() -> pd.DataFrame:
    """Combine split-level results used to display predictive uncertainty."""
    parts: list[pd.DataFrame] = []
    for model, path in SPLIT_SOURCES.items():
        part = pd.read_csv(path).copy()
        if model != "focal_cue":
            part["model"] = model
        parts.append(part)
    combined = pd.concat(parts, ignore_index=True, sort=False)
    duplicates = combined.duplicated(
        ["scenario", "model", "split"], keep=False
    )
    if duplicates.any():
        repeated = combined.loc[
            duplicates, ["scenario", "model", "split"]
        ]
        raise ValueError(
            f"Duplicate split results: {repeated.to_dict('records')}"
        )
    return combined


def _style_distribution_axis(
    axis: plt.Axes,
    split_results: pd.DataFrame,
    model_order: tuple[str, ...],
    *,
    title: str | None = None,
) -> None:
    split_counts = {
        model: len(split_results[split_results["model"] == model])
        for model in model_order
    }
    unique_counts = set(split_counts.values())
    if len(unique_counts) != 1 or 0 in unique_counts:
        raise ValueError(
            "Predictive models must provide the same nonzero number of split "
            f"results; found {split_counts}"
        )
    expected_splits = unique_counts.pop()
    positions = np.arange(len(model_order), dtype=float)
    train_positions = positions - 0.18
    test_positions = positions + 0.18
    train_values = []
    test_values = []
    for model in model_order:
        model_rows = split_results[split_results["model"] == model].sort_values(
            "split"
        )
        if len(model_rows) != expected_splits:
            raise ValueError(
                f"Expected {expected_splits} split results for {model}; "
                f"found {len(model_rows)}"
            )
        train_values.append(model_rows["train_accuracy"].to_numpy())
        test_values.append(model_rows["test_accuracy"].to_numpy())

    common_box = {
        "widths": 0.31,
        "whis": (0, 100),
        "showfliers": False,
        "patch_artist": True,
        "medianprops": {"color": "#111827", "linewidth": 1.15},
        "whiskerprops": {"color": "#4B5563", "linewidth": 0.9},
        "capprops": {"color": "#4B5563", "linewidth": 0.9},
    }
    train_boxes = axis.boxplot(
        train_values,
        positions=train_positions,
        boxprops={"facecolor": "#D1D5DB", "edgecolor": "#6B7280"},
        **common_box,
    )
    test_boxes = axis.boxplot(
        test_values,
        positions=test_positions,
        boxprops={"edgecolor": "#374151"},
        **common_box,
    )
    for box, model in zip(test_boxes["boxes"], model_order):
        box.set_facecolor(MODEL_COLORS[model])
        box.set_alpha(0.72)

    test_means = np.asarray([values.mean() for values in test_values])
    axis.scatter(
        test_positions,
        test_means,
        marker="D",
        color="#FFFFFF",
        edgecolor="#111827",
        linewidth=0.55,
        s=20,
        zorder=5,
    )
    axis.axhline(
        0.5,
        color="#4B5563",
        linewidth=1.0,
        linestyle=(0, (4, 3)),
        zorder=0,
    )
    axis.set_ylim(0.49, 0.84)
    axis.set_xticks(
        positions,
        [
            "Party\ncue"
            if model == "party_match_else_random"
            else MODEL_LABELS[model]
            for model in model_order
        ],
    )
    axis.grid(axis="y", color="#D1D5DB", linewidth=0.7, alpha=0.7)
    axis.set_axisbelow(True)
    axis.spines[["top", "right"]].set_visible(False)
    axis.tick_params(axis="x", length=0, pad=4)
    if title is not None:
        axis.set_title(title, fontsize=9, weight="bold", pad=7)

    for position, mean, values in zip(test_positions, test_means, test_values):
        axis.text(
            position,
            max(values) + 0.006,
            f"{mean:.3f}",
            ha="center",
            va="bottom",
            fontsize=6.2,
            color="#111827",
            zorder=5,
        )


def main() -> None:
    summary = _load_figure_summary()
    split_results = _load_figure_splits()
    plt.rcParams.update(
        {
            "font.size": 8,
            "axes.labelsize": 8.5,
            "xtick.labelsize": 6.5,
            "ytick.labelsize": 7.5,
        }
    )
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    appendix_figure, axes = plt.subplots(
        1,
        len(APPENDIX_SCENARIOS),
        figsize=(11.4, 3.1),
        sharey=True,
    )
    for axis, (scenario, title, cue_model) in zip(
        axes,
        APPENDIX_SCENARIOS,
    ):
        _, model_order = _scenario_results(summary, scenario, cue_model)
        task_splits = split_results[split_results["scenario"] == scenario]
        _style_distribution_axis(
            axis, task_splits, model_order, title=title
        )
    axes[0].set_ylabel("Accuracy")
    appendix_figure.legend(
        handles=[
            Patch(
                facecolor="#D1D5DB", edgecolor="#6B7280", label="Train"
            ),
            Patch(
                facecolor="#4E79A7",
                edgecolor="#374151",
                alpha=0.72,
                label="Test",
            ),
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, 1.01),
        frameon=False,
        ncol=2,
    )
    appendix_figure.tight_layout(rect=(0, 0, 1, 0.91))
    for extension in ("png", "pdf"):
        appendix_figure.savefig(
            FIGURES_DIR / f"appendix_predictive_train_test.{extension}",
            dpi=300,
            bbox_inches="tight",
        )
    plt.close(appendix_figure)


if __name__ == "__main__":
    main()
