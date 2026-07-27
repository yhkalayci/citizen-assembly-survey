"""Plot mean held-out accuracy for every predictive model, one task at a time."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
SUMMARY_PATH = HERE / "predictive_models.csv"
OUTPUT_DIR = HERE / "plots"
SCENARIOS = {
    "general": "General Assembly",
    "climate": "Climate Assembly",
    "climate_with_party": "Climate Assembly with Party",
}
MODEL_ORDER = (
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
)
SCENARIO_MODEL_ORDER = {
    "general": tuple(
        model
        for model in MODEL_ORDER
        if model not in {"climate_match_else_random", "climate_protected_l1"}
    ),
    "climate": tuple(
        model
        for model in MODEL_ORDER
        if model not in {"party_match_else_random", "party_protected_l1"}
    ),
    "climate_with_party": tuple(
        model
        for model in MODEL_ORDER
        if model != "climate_protected_l1"
    ),
}
MODEL_LABELS = {
    "weighted_l1": "Weighted\nL1",
    "category_metric": "Category\nmetric",
    "sparse_cross_metric": "Sparse cross\nmetric",
    "party_protected_l1": "Party-protected\nL1",
    "climate_protected_l1": "Climate-protected\nL1",
    "attribute_match_count": "Attribute\nmatch count",
    "party_match_else_random": "Party match\nelse random",
    "climate_match_else_random": "Climate match\nelse random",
    "amce_matching_tree": "AMCE-ordered\nmatch tree",
    "regular_bt": "Regular BT",
    "conditional_bt": "Conditional BT",
}
MODEL_COLORS = {
    "weighted_l1": "#8c8c8c",
    "category_metric": "#2f6f9f",
    "sparse_cross_metric": "#76b7b2",
    "party_protected_l1": "#7b61a8",
    "climate_protected_l1": "#9c755f",
    "attribute_match_count": "#4e79a7",
    "party_match_else_random": "#b07aa1",
    "climate_match_else_random": "#f28e2b",
    "amce_matching_tree": "#0f766e",
    "regular_bt": "#59a14f",
    "conditional_bt": "#d1495b",
}


def plot_task_accuracies(
    summary_path: str | Path = SUMMARY_PATH,
    output_dir: str | Path = OUTPUT_DIR,
) -> dict:
    """Create separate PNG and SVG held-out-accuracy plots for all tasks."""
    summary = pd.read_csv(summary_path)
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    outputs: list[str] = []
    for scenario, title in SCENARIOS.items():
        model_order = SCENARIO_MODEL_ORDER[scenario]
        task = summary[summary["scenario"] == scenario].set_index("model")
        missing = set(model_order) - set(task.index)
        if missing:
            raise ValueError(f"Missing models for {scenario}: {sorted(missing)}")
        unexpected = set(task.index) - set(model_order)
        if unexpected:
            raise ValueError(
                f"Unexpected models for {scenario}: {sorted(unexpected)}"
            )
        task = task.loc[list(model_order)]
        means = task["mean_test_accuracy"].to_numpy()
        errors = task["sd_test_accuracy"].to_numpy()
        x = np.arange(len(task))

        figure, axis = plt.subplots(figsize=(16.5, 6.7))
        bars = axis.bar(
            x,
            means,
            yerr=errors,
            capsize=3,
            color=[MODEL_COLORS[model] for model in model_order],
            edgecolor="white",
            linewidth=0.8,
        )
        axis.axhline(0.5, color="#555555", linewidth=1, linestyle="--")
        axis.set_ylim(0.45, 0.82)
        axis.set_ylabel("Mean held-out comparison accuracy")
        figure.suptitle(
            f"{title}: predictive accuracy",
            fontsize=15,
            weight="bold",
            y=0.95,
        )
        axis.set_title(
            "Mean ± 1 SD across 20 participant-held-out 85/15 splits",
            fontsize=10,
            color="#555555",
            pad=12,
        )
        axis.set_xticks(x, [MODEL_LABELS[model] for model in model_order])
        axis.grid(axis="y", alpha=0.22)
        axis.set_axisbelow(True)
        axis.spines[["top", "right"]].set_visible(False)
        for bar, mean in zip(bars, means):
            axis.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() - 0.012,
                f"{mean:.3f}",
                ha="center",
                va="top",
                fontsize=8.5,
                color="white",
                weight="bold",
            )
        figure.tight_layout(rect=(0.01, 0.05, 0.99, 0.92))
        for extension in ("png", "svg"):
            path = destination / f"{scenario}_mean_test_accuracy.{extension}"
            figure.savefig(path, dpi=200, bbox_inches="tight")
            outputs.append(str(path))
        plt.close(figure)
    return {"plots": outputs, "tasks": len(SCENARIOS)}


if __name__ == "__main__":
    print(json.dumps(plot_task_accuracies(), indent=2))
