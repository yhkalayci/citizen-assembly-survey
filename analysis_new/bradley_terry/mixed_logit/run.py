"""Train and evaluate mixed-logit models in the three assembly scenarios."""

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
    ChoiceDataset,
    load_scenario,
    respondent_split,
)
from bradley_terry.mixed_logit.model import (  # noqa: E402
    DEFAULT_RANDOM_SLOPE_ATTRIBUTES,
    MixedLogitTrainer,
)
from bradley_terry.model import symmetric_accuracy  # noqa: E402


DEFAULT_SEED = 20260719
DEFAULT_TEST_FRACTION = 0.15
DEFAULT_SPLITS = 20


def expected_calibration_error(
    y: np.ndarray,
    probability: np.ndarray,
    bins: int = 10,
) -> float:
    """Fixed-width expected calibration error on [0, 1]."""
    observed = np.asarray(y, dtype=int)
    predicted = np.asarray(probability, dtype=float)
    if len(observed) != len(predicted) or bins <= 0:
        raise ValueError("Aligned observations and a positive bin count are required")
    bin_index = np.minimum((predicted * bins).astype(int), bins - 1)
    error = 0.0
    for index in range(bins):
        selected = bin_index == index
        if selected.any():
            error += (
                selected.mean()
                * abs(observed[selected].mean() - predicted[selected].mean())
            )
    return float(error)


def _metrics(
    data: ChoiceDataset,
    mask: np.ndarray,
    probability: np.ndarray,
    y: np.ndarray,
) -> dict[str, float | int]:
    epsilon = np.finfo(float).eps
    clipped = np.clip(probability, epsilon, 1.0 - epsilon)
    score = np.log(clipped) - np.log1p(-clipped)
    accuracy, correctness = symmetric_accuracy(y, score)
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
    return {
        "accuracy": accuracy,
        "respondent_accuracy": float(respondent_accuracy.mean()),
        "log_loss": float(
            -(y * np.log(clipped) + (1 - y) * np.log1p(-clipped)).mean()
        ),
        "brier_score": float(np.mean((probability - y) ** 2)),
        "ece_10": expected_calibration_error(y, probability, bins=10),
        "rows": int(mask.sum()),
        "respondents": int(len(respondent_accuracy)),
        "ties": int(np.isclose(probability, 0.5, atol=1e-12, rtol=0.0).sum()),
        "candidate1_share": float(y.mean()),
        "majority_side_accuracy": float(max(y.mean(), 1.0 - y.mean())),
    }


def _summary(split_metrics: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for scenario, part in split_metrics.groupby("scenario", sort=False):
        first = part.iloc[0]
        row = {
            "model": "mixed_logit",
            "scenario": scenario,
            "condition": first["condition"],
            "label": first["label"],
            "task_scope": first["task_scope"],
            "interaction_mode": first["interaction_mode"],
            "random_slopes": first["random_slopes"],
            "attributes": first["attributes"],
            "attribute_count": int(first["attribute_count"]),
            "fixed_parameters": int(first["fixed_parameters"]),
            "population_covariance_parameters": int(
                first["population_covariance_parameters"]
            ),
            "respondents": int(first["total_respondents"]),
            "comparisons": int(first["total_rows"]),
            "splits": len(part),
        }
        for partition in ("train", "test"):
            for metric in (
                "accuracy",
                "respondent_accuracy",
                "log_loss",
                "brier_score",
                "ece_10",
            ):
                values = part[f"{partition}_{metric}"]
                row[f"mean_{partition}_{metric}"] = float(values.mean())
                row[f"sd_{partition}_{metric}"] = float(values.std(ddof=1))
        row["mean_generalization_gap"] = (
            row["mean_train_accuracy"] - row["mean_test_accuracy"]
        )
        rows.append(row)
    return pd.DataFrame(rows)


def _write_results_markdown(
    summary: pd.DataFrame,
    metadata: dict,
    path: Path,
) -> None:
    lines = [
        "# Mixed-logit held-out results",
        "",
        (
            f"Results use {metadata['splits']} respondent-held-out "
            f"{metadata['train_fraction']:.0%}/{metadata['test_fraction']:.0%} "
            "splits. Train metrics condition on training-participant random-effect "
            "modes; test metrics integrate over the population random-effect distribution."
        ),
        "",
        "| Scenario | Train accuracy | Test accuracy | Train log loss | Test log loss | Test Brier | Test ECE-10 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        lines.append(
            f"| {row['label']} | "
            f"{row['mean_train_accuracy']:.3f} | "
            f"{row['mean_test_accuracy']:.3f} | "
            f"{row['mean_train_log_loss']:.3f} | "
            f"{row['mean_test_log_loss']:.3f} | "
            f"{row['mean_test_brier_score']:.3f} | "
            f"{row['mean_test_ece_10']:.3f} |"
        )
    lines.extend(
        [
            "",
            "## Specification",
            "",
            (
                "- Fixed effects: conditional Bradley–Terry alternative main effects "
                "and all same-attribute observed participant–alternative interactions."
            ),
            (
                "- Random effects: correlated participant-specific slopes for "
                "`age_group`, `gender`, and `region` exact-match differences."
            ),
            "- No fixed or random intercept.",
            (
                "- Estimation: joint penalized modes plus Laplace posterior covariance "
                "moment updates (empirical-Bayes approximation)."
            ),
            (
                f"- Production approximation: {metadata['em_iterations']} covariance "
                f"updates initialized at random-slope SD "
                f"{metadata['initial_random_sd']:.2f}. Variance components remain "
                "regularized toward that initialization and are predictive "
                "hyperparameters, not fully converged inferential estimates."
            ),
            (
                "- New-participant prediction: deterministic Gauss–Hermite integration "
                "over the fitted zero-mean random-slope distribution."
            ),
            (
                "- ECE-10 uses ten fixed-width probability bins; lower log loss, "
                "Brier score, and ECE indicate better probabilistic predictions."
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
    interaction_mode: str = "same_attribute",
    regularization_c: float = 1.0,
    random_slope_attributes: tuple[str, ...] = DEFAULT_RANDOM_SLOPE_ATTRIBUTES,
    initial_random_sd: float = 0.5,
    em_iterations: int = 3,
    optimizer_max_iter: int = 250,
    task_scope: str = "direct",
) -> dict:
    """Run all scenarios and write split-level and aggregate outputs."""
    if split_count <= 0:
        raise ValueError("split_count must be positive")
    unknown = [scenario for scenario in scenarios if scenario not in SCENARIOS]
    if unknown:
        raise ValueError(f"Unknown scenarios: {unknown}")
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    split_rows: list[dict] = []
    fixed_rows: list[dict] = []
    random_rows: list[dict] = []
    diagnostic_rows: list[dict] = []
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
            participant_test, a_test, b_test, y_test = data.profiles(test_mask)
            trainer = MixedLogitTrainer(
                attributes=data.attributes,
                interaction_mode=interaction_mode,
                random_slope_attributes=random_slope_attributes,
                regularization_c=regularization_c,
                initial_random_sd=initial_random_sd,
                em_iterations=em_iterations,
                optimizer_max_iter=optimizer_max_iter,
            )
            predictor, diagnostics = trainer.fit(
                participant_train,
                a_train,
                b_train,
                y_train,
                respondent_ids=data.respondent_ids[train_mask],
                category_profiles=category_profiles,
            )
            train_probability = predictor.predict_proba_a(
                participant_train,
                a_train,
                b_train,
                respondent_ids=data.respondent_ids[train_mask],
                conditional=True,
            )
            # No test IDs are supplied: this necessarily integrates over the
            # zero-mean population distribution and cannot use test modes.
            test_probability = predictor.predict_proba_a(
                participant_test,
                a_test,
                b_test,
            )
            train_metrics = _metrics(
                data, train_mask, train_probability, y_train
            )
            test_metrics = _metrics(data, test_mask, test_probability, y_test)
            split_rows.append(
                {
                    "model": "mixed_logit",
                    "scenario": scenario,
                    "condition": data.condition,
                    "label": data.label,
                    "split": split,
                    "seed": seed + split,
                    "task_scope": task_scope,
                    "interaction_mode": interaction_mode,
                    "random_slopes": "|".join(random_slope_attributes),
                    "attributes": "|".join(data.attributes),
                    "attribute_count": len(data.attributes),
                    "fixed_parameters": diagnostics["fixed_parameter_count"],
                    "random_slope_count": diagnostics["random_slope_count"],
                    "population_covariance_parameters": diagnostics[
                        "population_covariance_parameters"
                    ],
                    "training_random_effect_modes": diagnostics[
                        "training_random_effect_modes"
                    ],
                    "total_rows": len(data.frame),
                    "total_respondents": int(np.unique(data.respondent_ids).size),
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
            for parameter, value in predictor.fixed_effects.items():
                fixed_rows.append(
                    {
                        "scenario": scenario,
                        "condition": data.condition,
                        "split": split,
                        "parameter": parameter,
                        "coefficient": float(value),
                    }
                )
            standard_deviations = predictor.random_effect_standard_deviations
            correlations = predictor.random_effect_correlations
            for row_attribute in random_slope_attributes:
                random_rows.append(
                    {
                        "scenario": scenario,
                        "condition": data.condition,
                        "split": split,
                        "parameter_type": "standard_deviation",
                        "row_attribute": row_attribute,
                        "column_attribute": row_attribute,
                        "value": float(standard_deviations[row_attribute]),
                    }
                )
                for column_attribute in random_slope_attributes:
                    if random_slope_attributes.index(column_attribute) <= (
                        random_slope_attributes.index(row_attribute)
                    ):
                        continue
                    random_rows.append(
                        {
                            "scenario": scenario,
                            "condition": data.condition,
                            "split": split,
                            "parameter_type": "correlation",
                            "row_attribute": row_attribute,
                            "column_attribute": column_attribute,
                            "value": float(
                                correlations.loc[row_attribute, column_attribute]
                            ),
                        }
                    )
            for item in diagnostics["history"]:
                diagnostic_rows.append(
                    {
                        "scenario": scenario,
                        "condition": data.condition,
                        "split": split,
                        **{
                            key: (
                                json.dumps(value)
                                if isinstance(value, list)
                                else value
                            )
                            for key, value in item.items()
                        },
                    }
                )
            if split == 0:
                scenario_metadata[scenario] = {
                    "condition": data.condition,
                    "label": data.label,
                    "attributes": list(data.attributes),
                    "rows": len(data.frame),
                    "respondents": int(np.unique(data.respondent_ids).size),
                    "fixed_parameters": diagnostics["fixed_parameter_count"],
                    "random_slope_count": diagnostics["random_slope_count"],
                    "population_covariance_parameters": diagnostics[
                        "population_covariance_parameters"
                    ],
                    "reference_categories": (
                        predictor.fixed_predictor.reference_categories
                    ),
                }

    split_metrics = pd.DataFrame(split_rows)
    summary = _summary(split_metrics)
    metadata = {
        "model": "mixed logit / random-coefficient conditional Bradley-Terry",
        "formula": (
            "logit P(a chosen | participant i) = fixed_conditional_BT + "
            "match_difference' u_i; u_i ~ Normal(0, Sigma)"
        ),
        "fixed_interaction_mode": interaction_mode,
        "random_slope_attributes": list(random_slope_attributes),
        "random_slope_definition": (
            "I(participant attribute = candidate-a attribute) - "
            "I(participant attribute = candidate-b attribute)"
        ),
        "ordinary_intercept": False,
        "random_intercept": False,
        "estimation": (
            "Laplace empirical Bayes: joint fixed coefficients and training-"
            "participant modes, with posterior second-moment covariance updates"
        ),
        "approximation_caveat": (
            "The limited covariance-update schedule is a computationally practical "
            "predictive approximation. Random-effect covariance estimates remain "
            "regularized toward the stated initial SD and should not be interpreted "
            "as fully converged variance-component estimates."
        ),
        "em_iterations": em_iterations,
        "initial_random_sd": initial_random_sd,
        "optimizer": "L-BFGS-B",
        "optimizer_max_iter": optimizer_max_iter,
        "new_participant_prediction": (
            "integrate over N(0, Sigma) with 15-point univariate "
            "Gauss-Hermite quadrature; no held-out participant mode"
        ),
        "task_scope": task_scope,
        "split_unit": "respondent",
        "seed": seed,
        "splits": split_count,
        "test_fraction": test_fraction,
        "train_fraction": 1.0 - test_fraction,
        "metrics": {
            "accuracy": "comparison-level; exact 0.5 ties count half-correct",
            "log_loss": "binary cross-entropy",
            "brier_score": "mean squared probability error",
            "ece_10": "expected calibration error; 10 fixed-width bins",
        },
        "comparisons_path": str(Path(comparisons_path).resolve()),
        "scenarios": scenario_metadata,
    }
    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    summary.to_csv(destination / "summary.csv", index=False)
    pd.DataFrame(fixed_rows).to_csv(
        destination / "fixed_effects.csv", index=False
    )
    pd.DataFrame(random_rows).to_csv(
        destination / "random_effects.csv", index=False
    )
    pd.DataFrame(diagnostic_rows).to_csv(
        destination / "optimization_diagnostics.csv", index=False
    )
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
    parser.add_argument(
        "--interaction-mode",
        choices=["main_effects", "same_attribute", "full"],
        default="same_attribute",
    )
    parser.add_argument("--regularization-c", type=float, default=1.0)
    parser.add_argument("--initial-random-sd", type=float, default=0.5)
    parser.add_argument("--em-iterations", type=int, default=3)
    parser.add_argument("--optimizer-max-iter", type=int, default=250)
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
        interaction_mode=arguments.interaction_mode,
        regularization_c=arguments.regularization_c,
        initial_random_sd=arguments.initial_random_sd,
        em_iterations=arguments.em_iterations,
        optimizer_max_iter=arguments.optimizer_max_iter,
        task_scope=arguments.task_scope,
    )
    print(json.dumps(result, indent=2))
