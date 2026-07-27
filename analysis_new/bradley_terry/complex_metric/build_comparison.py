"""Consolidate every complex-metric experiment with key baselines."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


HERE = Path(__file__).resolve().parent
BRADLEY_TERRY_DIR = HERE.parent
SCENARIO_ORDER = ("general", "climate", "climate_with_party")


def build_comparison() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    sources = {
        "results": [
            "quadratic_profile_metric",
            "category_cross_metric",
            "nonnegative_category_cross_metric",
        ],
        "results_sparse": ["sparse_category_cross_metric"],
        "results_compact": [
            "compact_category_cross_metric",
            "cubic_category_cross_metric",
        ],
        "results_category_tuned": [
            "category_metric",
            "nonnegative_category_metric",
        ],
    }
    for directory, models in sources.items():
        path = HERE / directory / "summary.csv"
        frame = pd.read_csv(path)
        frame = frame[frame["model"].isin(models)].copy()
        frame["source"] = str(path.relative_to(BRADLEY_TERRY_DIR.parent))
        frames.append(frame)

    experiments = pd.concat(frames, ignore_index=True)
    selected_columns = [
        "model",
        "scenario",
        "model_parameters",
        "mean_train_accuracy",
        "mean_test_accuracy",
        "sd_test_accuracy",
        "mean_generalization_gap",
        "mean_test_log_loss",
        "mean_test_brier_score",
        "source",
    ]
    experiments = experiments[selected_columns]

    registry = pd.read_csv(BRADLEY_TERRY_DIR / "predictive_models.csv")
    baselines = registry[
        registry["model"].isin(["weighted_l1", "conditional_bt"])
    ].copy()
    baselines = baselines.assign(
        source="bradley_terry/predictive_models.csv"
    )
    baselines = baselines[selected_columns]
    result = pd.concat([baselines, experiments], ignore_index=True)
    result["scenario"] = pd.Categorical(
        result["scenario"],
        categories=SCENARIO_ORDER,
        ordered=True,
    )
    result = result.sort_values(
        ["scenario", "mean_test_accuracy"],
        ascending=[True, False],
    ).reset_index(drop=True)
    result["scenario"] = result["scenario"].astype(str)
    result.to_csv(HERE / "model_comparison.csv", index=False)
    return result


if __name__ == "__main__":
    comparison = build_comparison()
    print(comparison.to_string(index=False))
