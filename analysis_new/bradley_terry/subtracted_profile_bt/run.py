"""Train regular BT models on participant-subtracted candidate profiles."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
BRADLEY_TERRY_DIR = HERE.parent
ANALYSIS_DIR = BRADLEY_TERRY_DIR.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.data import (  # noqa: E402
    SCENARIOS,
    load_scenario,
    respondent_split,
)
from bradley_terry.run import _metrics  # noqa: E402
from bradley_terry.subtracted_profile_bt.model import (  # noqa: E402
    SubtractedProfileBTTrainer,
)


DEFAULT_SEED = 20260719
DEFAULT_TEST_FRACTION = 0.15
DEFAULT_SPLITS = 20


def _summary(split_metrics: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for scenario, part in split_metrics.groupby("scenario", sort=False):
        first = part.iloc[0]
        rows.append(
            {
                "scenario": scenario,
                "condition": first["condition"],
                "label": first["label"],
                "task_scope": first["task_scope"],
                "attributes": first["attributes"],
                "attribute_count": int(first["attribute_count"]),
                "encoded_profile_features": int(
                    first["encoded_profile_features"]
                ),
                "model_parameters": int(first["model_parameters"]),
                "respondents": int(first["total_respondents"]),
                "comparisons": int(first["total_rows"]),
                "splits": len(part),
                "mean_train_accuracy": float(
                    part["train_accuracy"].mean()
                ),
                "sd_train_accuracy": float(part["train_accuracy"].std(ddof=1)),
                "mean_test_accuracy": float(part["test_accuracy"].mean()),
                "sd_test_accuracy": float(part["test_accuracy"].std(ddof=1)),
                "mean_generalization_gap": float(
                    (part["train_accuracy"] - part["test_accuracy"]).mean()
                ),
                "mean_train_log_loss": float(
                    part["train_log_loss"].mean()
                ),
                "mean_test_log_loss": float(part["test_log_loss"].mean()),
                "mean_train_brier_score": float(
                    part["train_brier_score"].mean()
                ),
                "mean_test_brier_score": float(
                    part["test_brier_score"].mean()
                ),
                "mean_train_expected_calibration_error": float(
                    part["train_expected_calibration_error"].mean()
                ),
                "mean_test_expected_calibration_error": float(
                    part["test_expected_calibration_error"].mean()
                ),
            }
        )
    return pd.DataFrame(rows)


def _write_results(
    summary: pd.DataFrame,
    path: Path,
) -> None:
    lines = [
        "# Participant-subtracted regular BT results",
        "",
        (
            "For each comparison the model constructs `r_pa=x_a-z_p` and "
            "`r_pb=x_b-z_p`, then fits regular BT to `r_pa-r_pb`."
        ),
        (
            "Because the BT score is linear, the participant terms cancel: "
            "`(x_a-z_p)-(x_b-z_p)=x_a-x_b`."
        ),
        "",
        "| Scenario | Train accuracy | Test accuracy | Test log loss |",
        "|---|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        lines.append(
            f"| {row['label']} | {row['mean_train_accuracy']:.3f} | "
            f"{row['mean_test_accuracy']:.3f} | "
            f"{row['mean_test_log_loss']:.3f} |"
        )
    lines.extend(
        [
            "",
            (
                "All metrics average 20 reproducible 85/15 splits by participant. "
                "No participant contributes responses to both partitions."
            ),
            "",
        ]
    )
    path.write_text("\n".join(lines))


def run_experiment(
    comparisons_path: str | Path = ANALYSIS_DIR / "data" / "comparisons.csv",
    output_dir: str | Path = HERE / "results",
    scenarios: tuple[str, ...] = tuple(SCENARIOS),
    split_count: int = DEFAULT_SPLITS,
    test_fraction: float = DEFAULT_TEST_FRACTION,
    seed: int = DEFAULT_SEED,
    regularization_c: float = 1.0,
    max_iter: int = 5000,
    task_scope: str = "direct",
) -> dict:
    """Train and evaluate the subtracted-profile BT specification."""
    if split_count <= 0:
        raise ValueError("split_count must be positive")
    unknown = [scenario for scenario in scenarios if scenario not in SCENARIOS]
    if unknown:
        raise ValueError(f"Unknown scenarios: {unknown}")
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    split_rows: list[dict] = []
    coefficient_rows: list[dict] = []
    scenario_metadata: dict[str, dict] = {}
    for scenario in scenarios:
        data = load_scenario(comparisons_path, scenario, task_scope)
        participant_all, a_all, b_all, _ = data.profiles()
        category_profiles = pd.concat(
            [participant_all, a_all, b_all],
            ignore_index=True,
        )
        for split in range(split_count):
            split_seed = seed + split
            train_mask, test_mask = respondent_split(
                data,
                test_fraction=test_fraction,
                seed=split_seed,
            )
            participant_train, a_train, b_train, y_train = data.profiles(
                train_mask
            )
            predictor = SubtractedProfileBTTrainer(
                attributes=data.attributes,
                regularization_c=regularization_c,
                max_iter=max_iter,
            ).fit(
                participant_train,
                a_train,
                b_train,
                y_train,
                category_profiles=category_profiles,
            )
            participant_test, a_test, b_test, y_test = data.profiles(test_mask)
            train_scores = predictor.decision_function(
                participant_train, a_train, b_train
            )
            test_scores = predictor.decision_function(
                participant_test, a_test, b_test
            )
            train_metrics = _metrics(
                data, train_mask, train_scores, y_train
            )
            test_metrics = _metrics(data, test_mask, test_scores, y_test)
            split_rows.append(
                {
                    "model": "subtracted_profile_bt",
                    "scenario": scenario,
                    "condition": data.condition,
                    "label": data.label,
                    "split": split,
                    "seed": split_seed,
                    "task_scope": task_scope,
                    "profile_transformation": (
                        "relative_a=x_a-z_p; relative_b=x_b-z_p"
                    ),
                    "attributes": "|".join(data.attributes),
                    "attribute_count": len(data.attributes),
                    "encoded_profile_features": len(
                        predictor.encoded_feature_names
                    ),
                    "model_parameters": len(predictor.encoded_feature_names),
                    "optimizer_iterations": int(
                        np.max(predictor.classifier.n_iter_)
                    ),
                    "total_rows": len(data.frame),
                    "total_respondents": int(
                        np.unique(data.respondent_ids).size
                    ),
                    "excluded_incomplete_rows": data.excluded_incomplete_rows,
                    **{
                        f"train_{key}": value
                        for key, value in train_metrics.items()
                    },
                    **{
                        f"test_{key}": value
                        for key, value in test_metrics.items()
                    },
                }
            )
            for parameter, value in predictor.coefficients.items():
                coefficient_rows.append(
                    {
                        "scenario": scenario,
                        "condition": data.condition,
                        "split": split,
                        "parameter": parameter,
                        "coefficient": float(value),
                    }
                )
            if split == 0:
                scenario_metadata[scenario] = {
                    "condition": data.condition,
                    "label": data.label,
                    "attributes": list(data.attributes),
                    "rows": len(data.frame),
                    "respondents": int(np.unique(data.respondent_ids).size),
                    "encoded_profile_features": len(
                        predictor.encoded_feature_names
                    ),
                    "model_parameters": len(predictor.encoded_feature_names),
                    "reference_categories": predictor.reference_categories,
                }

    split_metrics = pd.DataFrame(split_rows)
    coefficients = pd.DataFrame(coefficient_rows)
    summary = _summary(split_metrics)
    metadata = {
        "model": "regular Bradley-Terry on participant-subtracted profiles",
        "relative_profile_a": "x_a - z_p",
        "relative_profile_b": "x_b - z_p",
        "formula": "logit P(a chosen) = theta'[(x_a-z_p)-(x_b-z_p)]",
        "linear_cancellation": (
            "(x_a-z_p)-(x_b-z_p)=x_a-x_b; equivalent to main-effects BT"
        ),
        "ordinary_intercept": False,
        "regularization": "L2",
        "regularization_c": regularization_c,
        "encoder": "reference-category one-hot; shared across profile roles",
        "task_scope": task_scope,
        "split_unit": "respondent",
        "seed": seed,
        "splits": split_count,
        "test_fraction": test_fraction,
        "train_fraction": 1.0 - test_fraction,
        "comparisons_path": str(Path(comparisons_path).resolve()),
        "scenarios": scenario_metadata,
    }
    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    coefficients.to_csv(destination / "coefficients.csv", index=False)
    summary.to_csv(destination / "summary.csv", index=False)
    (destination / "metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    _write_results(summary, destination / "RESULTS.md")
    return {
        "output_dir": str(destination.resolve()),
        "summary": summary.to_dict("records"),
        "metadata": metadata,
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        type=Path,
        default=ANALYSIS_DIR / "data" / "comparisons.csv",
    )
    parser.add_argument("--output-dir", type=Path, default=HERE / "results")
    parser.add_argument(
        "--scenarios",
        nargs="+",
        choices=list(SCENARIOS),
        default=list(SCENARIOS),
    )
    parser.add_argument("--splits", type=int, default=DEFAULT_SPLITS)
    parser.add_argument("--test-fraction", type=float, default=DEFAULT_TEST_FRACTION)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--regularization-c", type=float, default=1.0)
    parser.add_argument("--max-iter", type=int, default=5000)
    parser.add_argument(
        "--task-scope",
        choices=["direct", "all"],
        default="direct",
    )
    return parser.parse_args()


if __name__ == "__main__":
    arguments = _parse_args()
    result = run_experiment(
        comparisons_path=arguments.data,
        output_dir=arguments.output_dir,
        scenarios=tuple(arguments.scenarios),
        split_count=arguments.splits,
        test_fraction=arguments.test_fraction,
        seed=arguments.seed,
        regularization_c=arguments.regularization_c,
        max_iter=arguments.max_iter,
        task_scope=arguments.task_scope,
    )
    print(json.dumps(result, indent=2))
