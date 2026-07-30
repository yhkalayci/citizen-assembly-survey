"""Generate the paper's main and appendix predictive-model figures."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch


HERE = Path(__file__).resolve().parent
SUMMARY_PATH = HERE / "predictive_models.csv"
L2_SUMMARY_PATH = HERE / "large_margin_l2" / "results" / "summary.csv"
FIGURE_DIR = HERE.parents[1] / "aaai" / "figures"
ANALYSIS_FIGURE_DIR = HERE / "plots"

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


def _load_figure_summary(
    summary_path: str | Path = SUMMARY_PATH,
    l2_summary_path: str | Path = L2_SUMMARY_PATH,
) -> pd.DataFrame:
    """Combine the primary registry with standalone weighted-L2 results."""
    summary = pd.read_csv(summary_path)
    weighted_l2 = pd.read_csv(l2_summary_path).copy()
    weighted_l2["model"] = "weighted_l2"
    combined = pd.concat([summary, weighted_l2], ignore_index=True, sort=False)
    duplicates = combined.duplicated(["scenario", "model"], keep=False)
    if duplicates.any():
        repeated = combined.loc[duplicates, ["scenario", "model"]]
        raise ValueError(
            f"Duplicate figure results: {repeated.to_dict('records')}"
        )
    return combined


def _style_paired_axis(
    axis: plt.Axes,
    task: pd.DataFrame,
    model_order: tuple[str, ...],
    *,
    title: str | None = None,
) -> None:
    train_means = task["mean_train_accuracy"].to_numpy()
    test_means = task["mean_test_accuracy"].to_numpy()
    train_standard_deviations = task["sd_train_accuracy"].to_numpy()
    test_standard_deviations = task["sd_test_accuracy"].to_numpy()
    positions = np.arange(len(task))
    bar_width = 0.35
    colors = [MODEL_COLORS[model] for model in model_order]

    axis.bar(
        positions - bar_width / 2,
        train_means - 0.5,
        bottom=0.5,
        yerr=train_standard_deviations,
        color=colors,
        edgecolor="white",
        linewidth=0.8,
        capsize=2,
        width=bar_width,
        zorder=2,
    )
    test_bars = axis.bar(
        positions + bar_width / 2,
        test_means - 0.5,
        bottom=0.5,
        yerr=test_standard_deviations,
        color=colors,
        alpha=0.35,
        edgecolor=colors,
        linewidth=0.9,
        hatch="////",
        capsize=2,
        width=bar_width,
        zorder=3,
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

    for bar, mean, deviation in zip(
        test_bars,
        test_means,
        test_standard_deviations,
    ):
        axis.text(
            bar.get_x() + bar.get_width() / 2,
            mean + deviation + 0.006,
            f"{mean:.3f}",
            ha="center",
            va="bottom",
            fontsize=6.2,
            color="#111827",
            zorder=5,
        )


def main() -> None:
    summary = _load_figure_summary()
    plt.rcParams.update(
        {
            "font.size": 8,
            "axes.labelsize": 8.5,
            "xtick.labelsize": 6.5,
            "ytick.labelsize": 7.5,
        }
    )
    for destination in (FIGURE_DIR, ANALYSIS_FIGURE_DIR):
        destination.mkdir(parents=True, exist_ok=True)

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
        task, model_order = _scenario_results(summary, scenario, cue_model)
        _style_paired_axis(axis, task, model_order, title=title)
    axes[0].set_ylabel("Mean accuracy")
    appendix_figure.legend(
        handles=[
            Patch(facecolor="#6B7280", edgecolor="white", label="Train"),
            Patch(
                facecolor="#BFC3C9",
                edgecolor="#6B7280",
                hatch="////",
                label="Test",
            ),
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, 1.01),
        frameon=False,
        ncol=2,
    )
    appendix_figure.tight_layout(rect=(0, 0, 1, 0.91))
    for destination in (FIGURE_DIR, ANALYSIS_FIGURE_DIR):
        for extension in ("png", "pdf"):
            appendix_figure.savefig(
                destination / f"appendix_predictive_train_test.{extension}",
                dpi=300,
                bbox_inches="tight",
            )
    plt.close(appendix_figure)


if __name__ == "__main__":
    main()
