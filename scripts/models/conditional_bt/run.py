"""Train and evaluate conditional Bradley--Terry models in three scenarios."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


from ca_analysis.config import DATA_DIR, MODEL_RESULTS_DIR
from models.common.data import (  # noqa: E402
    SCENARIOS,
    ChoiceDataset,
    load_scenario,
    respondent_split,
)
from models.common.evaluation import metrics as _metrics, summarize as _summary
from models.conditional_bt.model import (  # noqa: E402
    INTERACTION_MODES,
    ConditionalBradleyTerryTrainer,
)


DEFAULT_SEED = 20260719
DEFAULT_TEST_FRACTION = 0.15
DEFAULT_SPLITS = 20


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
    comparisons_path: str | Path = DATA_DIR / "comparisons.csv",
    output_dir: str | Path = MODEL_RESULTS_DIR / "conditional_bt",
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
        default=DATA_DIR / "comparisons.csv",
        help="Clean comparison CSV.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=MODEL_RESULTS_DIR / "conditional_bt",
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
