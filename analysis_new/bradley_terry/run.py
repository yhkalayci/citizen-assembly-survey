"""Train and evaluate conditional Bradley--Terry models in three scenarios."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit


HERE = Path(__file__).resolve().parent
ANALYSIS_DIR = HERE.parent
ROOT = ANALYSIS_DIR.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.data import (  # noqa: E402
    SCENARIOS,
    ChoiceDataset,
    load_scenario,
    respondent_split,
)
from bradley_terry.model import (  # noqa: E402
    INTERACTION_MODES,
    ConditionalBradleyTerryTrainer,
    symmetric_accuracy,
)


DEFAULT_SEED = 20260719
DEFAULT_TEST_FRACTION = 0.15
DEFAULT_SPLITS = 20


def _metrics(
    data: ChoiceDataset,
    mask: np.ndarray,
    scores: np.ndarray,
    y: np.ndarray,
) -> dict[str, float | int]:
    accuracy, correctness = symmetric_accuracy(y, scores)
    respondent_accuracy = (
        pd.DataFrame(
            {
                "respondent_id": data.respondent_ids[mask],
                "correct": correctness,
            }
        )
        .groupby("respondent_id")["correct"]
        .mean()
    )
    signed_outcome = 2 * y - 1
    probabilities = expit(scores)
    bin_indices = np.clip(
        np.searchsorted(np.linspace(0.0, 1.0, 11), probabilities, side="right") - 1,
        0,
        9,
    )
    calibration_error = 0.0
    for bin_index in range(10):
        in_bin = bin_indices == bin_index
        if in_bin.any():
            calibration_error += float(in_bin.mean()) * abs(
                float(probabilities[in_bin].mean()) - float(y[in_bin].mean())
            )
    return {
        "accuracy": accuracy,
        "respondent_accuracy": float(respondent_accuracy.mean()),
        "log_loss": float(np.logaddexp(0.0, -signed_outcome * scores).mean()),
        "brier_score": float(np.mean((probabilities - y) ** 2)),
        "expected_calibration_error": calibration_error,
        "rows": int(mask.sum()),
        "respondents": int(len(respondent_accuracy)),
        "ties": int(np.isclose(scores, 0.0, atol=1e-12, rtol=0.0).sum()),
        "candidate1_share": float(y.mean()),
        "majority_side_accuracy": float(max(y.mean(), 1.0 - y.mean())),
    }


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
                "interaction_mode": first["interaction_mode"],
                "attributes": first["attributes"],
                "attribute_count": int(first["attribute_count"]),
                "encoded_profile_features": int(first["encoded_profile_features"]),
                "model_parameters": int(first["model_parameters"]),
                "respondents": int(first["total_respondents"]),
                "comparisons": int(first["total_rows"]),
                "splits": len(part),
                "mean_train_accuracy": float(part["train_accuracy"].mean()),
                "sd_train_accuracy": float(part["train_accuracy"].std(ddof=1)),
                "mean_test_accuracy": float(part["test_accuracy"].mean()),
                "sd_test_accuracy": float(part["test_accuracy"].std(ddof=1)),
                "mean_train_respondent_accuracy": float(
                    part["train_respondent_accuracy"].mean()
                ),
                "mean_test_respondent_accuracy": float(
                    part["test_respondent_accuracy"].mean()
                ),
                "mean_generalization_gap": float(
                    (part["train_accuracy"] - part["test_accuracy"]).mean()
                ),
                "mean_train_log_loss": float(part["train_log_loss"].mean()),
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
                "mean_test_majority_side_accuracy": float(
                    part["test_majority_side_accuracy"].mean()
                ),
            }
        )
    return pd.DataFrame(rows)


def _write_results_markdown(summary: pd.DataFrame, metadata: dict, path: Path) -> None:
    lines = [
        "# Conditional Bradley–Terry results",
        "",
        (
            f"Models use {metadata['splits']} reproducible respondent-held-out "
            f"splits ({metadata['train_fraction']:.0%} train / "
            f"{metadata['test_fraction']:.0%} test)."
        ),
        (
            "Accuracy is comparison-level accuracy; exact 0.5 probability ties "
            "count as half-correct."
        ),
        "",
        "| Scenario | Attributes | Parameters | Train accuracy | Test accuracy | Gap |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        lines.append(
            f"| {row['label']} | {row['attribute_count']} | "
            f"{row['model_parameters']} | "
            f"{row['mean_train_accuracy']:.3f} "
            f"(SD {row['sd_train_accuracy']:.3f}) | "
            f"{row['mean_test_accuracy']:.3f} "
            f"(SD {row['sd_test_accuracy']:.3f}) | "
            f"{row['mean_generalization_gap']:.3f} |"
        )
    lines.extend(
        [
            "",
            "## Specification",
            "",
            (
                f"- Interaction mode: `{metadata['interaction_mode']}` "
                "(alternative main effects plus same-attribute interactions by default)."
            ),
            f"- Task scope: `{metadata['task_scope']}`.",
            (
                "- Shared reference-category one-hot vocabulary from all scenario "
                "profiles; coefficients are fitted on training comparisons only."
            ),
            "- L2-regularized logistic regression with no intercept.",
            "- Split unit: respondent; no respondent appears in both partitions.",
            "",
            "The full split-level metrics and coefficients are in this directory.",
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
    interaction_mode: str = "same_attribute",
    regularization_c: float = 1.0,
    max_iter: int = 5000,
    task_scope: str = "direct",
) -> dict:
    """Run all requested scenarios and write machine-readable outputs."""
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
            train_mask, test_mask = respondent_split(
                data,
                test_fraction=test_fraction,
                seed=seed + split,
            )
            participant_train, a_train, b_train, y_train = data.profiles(train_mask)
            trainer = ConditionalBradleyTerryTrainer(
                attributes=data.attributes,
                interaction_mode=interaction_mode,
                regularization_c=regularization_c,
                max_iter=max_iter,
            )
            predictor = trainer.fit(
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
            train_metrics = _metrics(data, train_mask, train_scores, y_train)
            test_metrics = _metrics(data, test_mask, test_scores, y_test)
            split_rows.append(
                {
                    "scenario": scenario,
                    "condition": data.condition,
                    "label": data.label,
                    "split": split,
                    "seed": seed + split,
                    "task_scope": task_scope,
                    "interaction_mode": interaction_mode,
                    "attributes": "|".join(data.attributes),
                    "attribute_count": len(data.attributes),
                    "encoded_profile_features": len(
                        predictor.encoded_feature_names
                    ),
                    "model_parameters": len(predictor.design_feature_names),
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
                    "model_parameters": len(predictor.design_feature_names),
                    "reference_categories": predictor.reference_categories,
                }

    split_metrics = pd.DataFrame(split_rows)
    coefficients = pd.DataFrame(coefficient_rows)
    summary = _summary(split_metrics)
    metadata = {
        "model": "conditional Bradley-Terry / binary conditional logit",
        "formula": (
            "logit P(a chosen | c) = beta'(x_a-x_b) + "
            "participant-by-alternative-difference interactions"
        ),
        "interaction_mode": interaction_mode,
        "ordinary_intercept": False,
        "regularization": "L2",
        "regularization_c": regularization_c,
        "encoder": "reference-category one-hot; shared across profile roles",
        "encoder_fit_scope": (
            "all scenario profile levels without outcomes; coefficients use "
            "training comparisons only"
        ),
        "task_scope": task_scope,
        "ranking_orientation": (
            "ranking-derived rows are deterministically randomized left/right"
            if task_scope == "all"
            else "observed direct-task orientation"
        ),
        "split_unit": "respondent",
        "seed": seed,
        "splits": split_count,
        "test_fraction": test_fraction,
        "train_fraction": 1.0 - test_fraction,
        "tie_rule": "exact P(a)=0.5 predictions count as 0.5 correct",
        "comparisons_path": str(Path(comparisons_path).resolve()),
        "scenarios": scenario_metadata,
    }
    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    coefficients.to_csv(destination / "coefficients.csv", index=False)
    summary.to_csv(destination / "summary.csv", index=False)
    (destination / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    _write_results_markdown(summary, metadata, destination / "RESULTS.md")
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
        help="Clean comparison CSV.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=HERE / "results",
    )
    parser.add_argument(
        "--scenarios",
        nargs="+",
        choices=list(SCENARIOS),
        default=list(SCENARIOS),
    )
    parser.add_argument("--splits", type=int, default=DEFAULT_SPLITS)
    parser.add_argument("--test-fraction", type=float, default=DEFAULT_TEST_FRACTION)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--interaction-mode",
        choices=INTERACTION_MODES,
        default="same_attribute",
    )
    parser.add_argument("--regularization-c", type=float, default=1.0)
    parser.add_argument("--max-iter", type=int, default=5000)
    parser.add_argument(
        "--task-scope",
        choices=["direct", "all"],
        default="direct",
        help="'direct' uses randomized pairwise tasks; 'all' also uses ranking-derived pairs.",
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
        interaction_mode=arguments.interaction_mode,
        regularization_c=arguments.regularization_c,
        max_iter=arguments.max_iter,
        task_scope=arguments.task_scope,
    )
    print(json.dumps(result, indent=2))
