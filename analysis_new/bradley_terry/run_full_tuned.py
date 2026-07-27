"""Nested participant-level L2 tuning for conditional Bradley--Terry."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
ANALYSIS_DIR = HERE.parent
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
)
from bradley_terry.run import _metrics, _summary  # noqa: E402


DEFAULT_SEED = 20260719
DEFAULT_TEST_FRACTION = 0.15
DEFAULT_INNER_VALIDATION_FRACTION = 0.20
DEFAULT_SPLITS = 20
DEFAULT_C_GRID = (0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1.0)


def participant_subset_split(
    data: ChoiceDataset,
    eligible_mask: np.ndarray,
    validation_fraction: float,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Split eligible rows into disjoint participant-level fit/validation masks."""
    eligible = np.asarray(eligible_mask, dtype=bool)
    if eligible.shape != (len(data.frame),):
        raise ValueError("eligible_mask must align with the choice dataset")
    if not 0 < validation_fraction < 1:
        raise ValueError("validation_fraction must lie strictly between 0 and 1")
    eligible_ids = np.unique(data.respondent_ids[eligible])
    if len(eligible_ids) < 2:
        raise ValueError("At least two eligible participants are required")
    shuffled = np.random.default_rng(seed).permutation(eligible_ids)
    validation_count = max(1, round(validation_fraction * len(shuffled)))
    if validation_count == len(shuffled):
        validation_count -= 1
    validation_ids = set(shuffled[:validation_count])
    validation = eligible & np.fromiter(
        (
            respondent in validation_ids
            for respondent in data.respondent_ids
        ),
        dtype=bool,
        count=len(data.frame),
    )
    fit = eligible & ~validation
    fit_ids = set(data.respondent_ids[fit])
    validation_ids_observed = set(data.respondent_ids[validation])
    if fit_ids & validation_ids_observed:
        raise RuntimeError("Inner participant leakage detected")
    if np.any(fit & ~eligible) or np.any(validation & ~eligible):
        raise RuntimeError("Inner split escaped the outer training partition")
    return fit, validation


def _log_loss(y: np.ndarray, scores: np.ndarray) -> float:
    signed = 2 * np.asarray(y, dtype=int) - 1
    return float(np.logaddexp(0.0, -signed * scores).mean())


def _write_results_markdown(
    summary: pd.DataFrame,
    c_grid: tuple[float, ...],
    model_title: str,
    path: Path,
) -> None:
    lines = [
        f"# Nested-regularized {model_title}",
        "",
        (
            "For every outer respondent-held-out split, L2 strength is selected "
            "using an inner participant-level validation split and validation "
            "log loss. The outer test participants are untouched by selection."
        ),
        "",
        f"Candidate C values: `{list(c_grid)}`.",
        "",
        "| Scenario | Median selected C | Train accuracy | Test accuracy | Test log loss |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        lines.append(
            f"| {row['label']} | {row['median_selected_regularization_c']:.4g} | "
            f"{row['mean_train_accuracy']:.3f} | "
            f"{row['mean_test_accuracy']:.3f} | "
            f"{row['mean_test_log_loss']:.3f} |"
        )
    lines.append("")
    path.write_text("\n".join(lines))


def run_experiment(
    comparisons_path: str | Path = ANALYSIS_DIR / "data" / "comparisons.csv",
    output_dir: str | Path = HERE / "results_full_tuned",
    scenarios: tuple[str, ...] = tuple(SCENARIOS),
    split_count: int = DEFAULT_SPLITS,
    test_fraction: float = DEFAULT_TEST_FRACTION,
    inner_validation_fraction: float = DEFAULT_INNER_VALIDATION_FRACTION,
    seed: int = DEFAULT_SEED,
    c_grid: tuple[float, ...] = DEFAULT_C_GRID,
    max_iter: int = 5000,
    task_scope: str = "direct",
    interaction_mode: str = "full",
) -> dict:
    """Tune L2 strength inside outer training participants and evaluate."""
    if split_count <= 0:
        raise ValueError("split_count must be positive")
    if not c_grid or any(value <= 0 for value in c_grid):
        raise ValueError("c_grid must contain positive values")
    c_grid = tuple(sorted(set(float(value) for value in c_grid)))
    unknown = [scenario for scenario in scenarios if scenario not in SCENARIOS]
    if unknown:
        raise ValueError(f"Unknown scenarios: {unknown}")
    if interaction_mode not in ("same_attribute", "full"):
        raise ValueError(
            "Nested conditional tuning supports same_attribute or full"
        )
    if interaction_mode == "full":
        model_key = "conditional_bt_full_tuned"
        model_title = "full conditional BT"
        model_description = (
            "full conditional Bradley-Terry with nested L2 tuning"
        )
        formula = "beta^T d + p^T W d"
    else:
        model_key = "conditional_bt_block_tuned"
        model_title = "block conditional BT"
        model_description = (
            "block conditional Bradley-Terry with nested L2 tuning"
        )
        formula = "beta^T d + sum_h p_h^T W_h d_h"
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    split_rows: list[dict] = []
    coefficient_rows: list[dict] = []
    validation_rows: list[dict] = []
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
            outer_train, outer_test = respondent_split(
                data,
                test_fraction=test_fraction,
                seed=split_seed,
            )
            inner_fit, inner_validation = participant_subset_split(
                data,
                outer_train,
                validation_fraction=inner_validation_fraction,
                seed=seed + 10000 + split,
            )
            participant_fit, a_fit, b_fit, y_fit = data.profiles(inner_fit)
            participant_validation, a_validation, b_validation, y_validation = (
                data.profiles(inner_validation)
            )
            candidate_results: list[tuple[float, float]] = []
            for regularization_c in c_grid:
                candidate = ConditionalBradleyTerryTrainer(
                    attributes=data.attributes,
                    interaction_mode=interaction_mode,
                    regularization_c=regularization_c,
                    max_iter=max_iter,
                ).fit(
                    participant_fit,
                    a_fit,
                    b_fit,
                    y_fit,
                    category_profiles=category_profiles,
                )
                validation_scores = candidate.decision_function(
                    participant_validation,
                    a_validation,
                    b_validation,
                )
                validation_log_loss = _log_loss(
                    y_validation, validation_scores
                )
                validation_accuracy = candidate.score(
                    participant_validation,
                    a_validation,
                    b_validation,
                    y_validation,
                )
                candidate_results.append(
                    (validation_log_loss, regularization_c)
                )
                validation_rows.append(
                    {
                        "scenario": scenario,
                        "condition": data.condition,
                        "split": split,
                        "outer_seed": split_seed,
                        "inner_seed": seed + 10000 + split,
                        "regularization_c": regularization_c,
                        "validation_log_loss": validation_log_loss,
                        "validation_accuracy": validation_accuracy,
                        "fit_rows": int(inner_fit.sum()),
                        "validation_rows": int(inner_validation.sum()),
                        "fit_respondents": int(
                            np.unique(data.respondent_ids[inner_fit]).size
                        ),
                        "validation_respondents": int(
                            np.unique(
                                data.respondent_ids[inner_validation]
                            ).size
                        ),
                        "optimizer_iterations": int(
                            np.max(candidate.classifier.n_iter_)
                        ),
                    }
                )
            _, selected_c = min(candidate_results)

            participant_train, a_train, b_train, y_train = data.profiles(
                outer_train
            )
            predictor = ConditionalBradleyTerryTrainer(
                attributes=data.attributes,
                interaction_mode=interaction_mode,
                regularization_c=selected_c,
                max_iter=max_iter,
            ).fit(
                participant_train,
                a_train,
                b_train,
                y_train,
                category_profiles=category_profiles,
            )
            participant_test, a_test, b_test, y_test = data.profiles(outer_test)
            train_scores = predictor.decision_function(
                participant_train, a_train, b_train
            )
            test_scores = predictor.decision_function(
                participant_test, a_test, b_test
            )
            train_metrics = _metrics(
                data, outer_train, train_scores, y_train
            )
            test_metrics = _metrics(data, outer_test, test_scores, y_test)
            split_rows.append(
                {
                    "model": model_key,
                    "scenario": scenario,
                    "condition": data.condition,
                    "label": data.label,
                    "split": split,
                    "seed": split_seed,
                    "inner_seed": seed + 10000 + split,
                    "task_scope": task_scope,
                    "interaction_mode": interaction_mode,
                    "regularization_selection": (
                        "inner participant validation log loss"
                    ),
                    "selected_regularization_c": selected_c,
                    "regularization_c_grid": "|".join(
                        f"{value:g}" for value in c_grid
                    ),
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
                        "selected_regularization_c": selected_c,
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
    validation_metrics = pd.DataFrame(validation_rows)
    summary = _summary(split_metrics)
    selected = split_metrics.groupby("scenario")[
        "selected_regularization_c"
    ]
    summary = summary.merge(
        selected.agg(
            median_selected_regularization_c="median",
            min_selected_regularization_c="min",
            max_selected_regularization_c="max",
        ).reset_index(),
        on="scenario",
        how="left",
    )
    metadata = {
        "model": model_description,
        "formula": formula,
        "interaction_mode": interaction_mode,
        "ordinary_intercept": False,
        "regularization": "L2",
        "regularization_c_grid": list(c_grid),
        "selection_metric": "inner validation log loss",
        "selection_split_unit": "respondent",
        "inner_validation_fraction": inner_validation_fraction,
        "outer_split_unit": "respondent",
        "outer_test_fraction": test_fraction,
        "seed": seed,
        "splits": split_count,
        "task_scope": task_scope,
        "comparisons_path": str(Path(comparisons_path).resolve()),
        "scenarios": scenario_metadata,
    }
    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    coefficients.to_csv(destination / "coefficients.csv", index=False)
    validation_metrics.to_csv(
        destination / "inner_validation_metrics.csv", index=False
    )
    summary.to_csv(destination / "summary.csv", index=False)
    (destination / "metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    _write_results_markdown(
        summary,
        c_grid,
        model_title,
        destination / "RESULTS.md",
    )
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
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=HERE / "results_full_tuned",
    )
    parser.add_argument(
        "--scenarios",
        nargs="+",
        choices=list(SCENARIOS),
        default=list(SCENARIOS),
    )
    parser.add_argument("--splits", type=int, default=DEFAULT_SPLITS)
    parser.add_argument("--test-fraction", type=float, default=DEFAULT_TEST_FRACTION)
    parser.add_argument(
        "--inner-validation-fraction",
        type=float,
        default=DEFAULT_INNER_VALIDATION_FRACTION,
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--c-grid",
        nargs="+",
        type=float,
        default=list(DEFAULT_C_GRID),
    )
    parser.add_argument("--max-iter", type=int, default=5000)
    parser.add_argument(
        "--interaction-mode",
        choices=[
            mode
            for mode in INTERACTION_MODES
            if mode in ("same_attribute", "full")
        ],
        default="full",
    )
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
        inner_validation_fraction=arguments.inner_validation_fraction,
        seed=arguments.seed,
        c_grid=tuple(arguments.c_grid),
        max_iter=arguments.max_iter,
        task_scope=arguments.task_scope,
        interaction_mode=arguments.interaction_mode,
    )
    print(json.dumps(result, indent=2))
