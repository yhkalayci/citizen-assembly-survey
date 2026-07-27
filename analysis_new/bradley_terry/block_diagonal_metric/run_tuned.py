"""Nested tuning for the hinge-loss block-diagonal PSD metric."""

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

from bradley_terry.block_diagonal_metric.model import (  # noqa: E402
    LOSS_FUNCTIONS,
    build_block_diagonal_design,
    fit_block_diagonal_metric,
)
from bradley_terry.block_diagonal_metric.run import (  # noqa: E402
    DEFAULT_MARGIN,
    DEFAULT_SEED,
    DEFAULT_SPLITS,
    DEFAULT_TEST_FRACTION,
    _corrected_paired_test,
)
from bradley_terry.data import (  # noqa: E402
    SCENARIOS,
    load_scenario,
    respondent_split,
)
from bradley_terry.run import _metrics, _summary  # noqa: E402
from bradley_terry.run_full_tuned import participant_subset_split  # noqa: E402


DEFAULT_INNER_VALIDATION_FRACTION = 0.20
DEFAULT_REGULARIZATION_GRID = (
    0.0001,
    0.0003,
    0.001,
    0.003,
    0.01,
    0.03,
)


def _compare_results(
    tuned: pd.DataFrame,
    competitor_path: Path,
    competitor_name: str,
    test_fraction: float,
    interaction_mode: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    competitor = pd.read_csv(competitor_path)
    if interaction_mode is not None:
        competitor = competitor[
            (competitor["task_scope"] == "direct")
            & (competitor["interaction_mode"] == interaction_mode)
        ].copy()
    required = [
        "scenario",
        "split",
        "seed",
        "test_rows",
        "test_respondents",
        "test_accuracy",
        "test_respondent_accuracy",
    ]
    missing = [column for column in required if column not in competitor]
    if missing:
        raise ValueError(f"{competitor_name} results are missing columns: {missing}")
    merged = tuned.merge(
        competitor[required],
        on=["scenario", "split", "seed"],
        suffixes=("_tuned", "_competitor"),
        validate="one_to_one",
    )
    if len(merged) != len(tuned):
        raise RuntimeError(f"Tuned and {competitor_name} splits do not align")
    for column in ("test_rows", "test_respondents"):
        if not (
            merged[f"{column}_tuned"].to_numpy()
            == merged[f"{column}_competitor"].to_numpy()
        ).all():
            raise RuntimeError(
                f"Tuned and {competitor_name} {column} differ on shared splits"
            )
    merged["respondent_accuracy_difference"] = (
        merged["test_respondent_accuracy_tuned"]
        - merged["test_respondent_accuracy_competitor"]
    )
    rows: list[dict] = []
    for scenario, part in merged.groupby("scenario", sort=False):
        paired = _corrected_paired_test(
            part["respondent_accuracy_difference"],
            test_fraction,
        )
        rows.append({
            "scenario": scenario,
            "tuned_mean_accuracy": float(
                part["test_respondent_accuracy_tuned"].mean()
            ),
            f"{competitor_name}_mean_accuracy": float(
                part["test_respondent_accuracy_competitor"].mean()
            ),
            "competitor": competitor_name,
            **paired,
        })
    return merged, pd.DataFrame(rows)


def _write_report(
    summary: pd.DataFrame,
    fixed_comparison: pd.DataFrame,
    bt_comparison: pd.DataFrame,
    selections: pd.DataFrame,
    destination: Path,
) -> None:
    fixed = fixed_comparison.set_index("scenario")
    bt = bt_comparison.set_index("scenario")
    lines = [
        "# Nested-tuned block-diagonal PSD metric",
        "",
        (
            "Loss type and regularization strength are selected separately "
            "inside every outer training partition. Selection maximizes inner "
            "respondent-held-out accuracy, breaking ties by validation log "
            "loss. Outer test respondents are never used for selection."
        ),
        "",
        "| Scenario | Tuned PSD | Fixed PSD | Conditional BT | Tuned − fixed (95% CI) | Tuned − BT (95% CI) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        scenario = row["scenario"]
        fixed_row = fixed.loc[scenario]
        bt_row = bt.loc[scenario]
        lines.append(
            f"| {row['label']} | {row['mean_test_accuracy']:.3f} | "
            f"{fixed_row['fixed_psd_mean_accuracy']:.3f} | "
            f"{bt_row['conditional_bt_mean_accuracy']:.3f} | "
            f"{fixed_row['mean_difference']:+.3f} "
            f"[{fixed_row['ci_low']:+.3f}, {fixed_row['ci_high']:+.3f}] | "
            f"{bt_row['mean_difference']:+.3f} "
            f"[{bt_row['ci_low']:+.3f}, {bt_row['ci_high']:+.3f}] |"
        )
    lines.extend([
        "",
        "## Selected configurations",
        "",
        "| Scenario | Loss | Alpha | Splits selected |",
        "|---|---|---:|---:|",
    ])
    for row in selections.to_dict("records"):
        lines.append(
            f"| {row['scenario']} | {row['loss_function']} | "
            f"{row['regularization_strength']:.4g} | {row['splits']} |"
        )
    lines.extend([
        "",
        (
            "Paired intervals use the Nadeau–Bengio repeated-holdout "
            "correction. The fixed PSD benchmark uses ordinary hinge loss "
            "with alpha=0.001."
        ),
        "",
    ])
    (destination / "RESULTS.md").write_text("\n".join(lines))


def run_experiment(
    comparisons_path: str | Path = ANALYSIS_DIR / "data" / "comparisons.csv",
    output_dir: str | Path = HERE / "results_tuned",
    fixed_results_path: str | Path = HERE / "results" / "split_metrics.csv",
    bt_results_path: str | Path = BRADLEY_TERRY_DIR / "results" / "split_metrics.csv",
    scenarios: tuple[str, ...] = tuple(SCENARIOS),
    split_count: int = DEFAULT_SPLITS,
    test_fraction: float = DEFAULT_TEST_FRACTION,
    inner_validation_fraction: float = DEFAULT_INNER_VALIDATION_FRACTION,
    seed: int = DEFAULT_SEED,
    regularization_grid: tuple[float, ...] = DEFAULT_REGULARIZATION_GRID,
    loss_functions: tuple[str, ...] = LOSS_FUNCTIONS,
    margin: float = DEFAULT_MARGIN,
    max_iter: int = 500,
) -> dict:
    if split_count <= 0:
        raise ValueError("split_count must be positive")
    if not regularization_grid or any(value <= 0 for value in regularization_grid):
        raise ValueError("regularization_grid must contain positive values")
    regularization_grid = tuple(
        sorted(set(float(value) for value in regularization_grid))
    )
    loss_functions = tuple(dict.fromkeys(loss_functions))
    unknown_losses = [loss for loss in loss_functions if loss not in LOSS_FUNCTIONS]
    if unknown_losses:
        raise ValueError(f"Unknown loss functions: {unknown_losses}")
    unknown_scenarios = [
        scenario for scenario in scenarios if scenario not in SCENARIOS
    ]
    if unknown_scenarios:
        raise ValueError(f"Unknown scenarios: {unknown_scenarios}")

    split_rows: list[dict] = []
    validation_rows: list[dict] = []
    weight_rows: list[dict] = []
    distance_rows: list[dict] = []
    scenario_metadata: dict[str, dict] = {}
    for scenario in scenarios:
        data = load_scenario(comparisons_path, scenario, task_scope="direct")
        participant, candidate_a, candidate_b, outcomes = data.profiles()
        category_profiles = pd.concat(
            [participant, candidate_a, candidate_b],
            ignore_index=True,
        )
        design = build_block_diagonal_design(
            participant,
            candidate_a,
            candidate_b,
            data.attributes,
            category_profiles=category_profiles,
        )
        scenario_metadata[scenario] = {
            "condition": data.condition,
            "label": data.label,
            "attributes": list(data.attributes),
            "rows": len(data.frame),
            "respondents": int(np.unique(data.respondent_ids).size),
            "parameters": design.parameter_count,
        }
        for split in range(split_count):
            split_seed = seed + split
            outer_train, outer_test = respondent_split(
                data,
                test_fraction=test_fraction,
                seed=split_seed,
            )
            inner_seed = seed + 10000 + split
            inner_fit, inner_validation = participant_subset_split(
                data,
                outer_train,
                validation_fraction=inner_validation_fraction,
                seed=inner_seed,
            )
            candidates: list[dict] = []
            for loss_function in loss_functions:
                for regularization_strength in regularization_grid:
                    try:
                        predictor = fit_block_diagonal_metric(
                            design,
                            outcomes,
                            training_mask=inner_fit,
                            regularization_strength=regularization_strength,
                            margin=margin,
                            loss_function=loss_function,
                            max_iter=max_iter,
                            fallback_solver=None,
                        )
                    except RuntimeError as error:
                        failed = {
                            "scenario": scenario,
                            "condition": data.condition,
                            "split": split,
                            "outer_seed": split_seed,
                            "inner_seed": inner_seed,
                            "loss_function": loss_function,
                            "regularization_strength": regularization_strength,
                            "validation_accuracy": np.nan,
                            "validation_log_loss": np.nan,
                            "inner_fit_rows": int(inner_fit.sum()),
                            "inner_validation_rows": int(inner_validation.sum()),
                            "inner_fit_respondents": int(
                                np.unique(data.respondent_ids[inner_fit]).size
                            ),
                            "inner_validation_respondents": int(
                                np.unique(data.respondent_ids[inner_validation]).size
                            ),
                            "optimizer_status": f"failed: {error}",
                            "optimizer_converged": False,
                            "optimizer_iterations": 0,
                        }
                        candidates.append(failed)
                        validation_rows.append(failed)
                        continue
                    scores = predictor.probability_score(design)
                    validation = _metrics(
                        data,
                        inner_validation,
                        scores[inner_validation],
                        outcomes[inner_validation],
                    )
                    candidate = {
                        "scenario": scenario,
                        "condition": data.condition,
                        "split": split,
                        "outer_seed": split_seed,
                        "inner_seed": inner_seed,
                        "loss_function": loss_function,
                        "regularization_strength": regularization_strength,
                        "validation_accuracy": validation["respondent_accuracy"],
                        "validation_log_loss": validation["log_loss"],
                        "inner_fit_rows": int(inner_fit.sum()),
                        "inner_validation_rows": int(inner_validation.sum()),
                        "inner_fit_respondents": int(
                            np.unique(data.respondent_ids[inner_fit]).size
                        ),
                        "inner_validation_respondents": int(
                            np.unique(data.respondent_ids[inner_validation]).size
                        ),
                        "optimizer_status": predictor.solver_status,
                        "optimizer_converged": predictor.converged,
                        "optimizer_iterations": predictor.iterations,
                    }
                    candidates.append(candidate)
                    validation_rows.append(candidate)
            converged_candidates = [
                candidate
                for candidate in candidates
                if candidate["optimizer_converged"]
            ]
            if not converged_candidates:
                raise RuntimeError("No inner hyperparameter candidate converged")
            ordered_candidates = sorted(
                converged_candidates,
                key=lambda row: (
                    -row["validation_accuracy"],
                    row["validation_log_loss"],
                    -row["regularization_strength"],
                    row["loss_function"],
                ),
            )
            selected = None
            predictor = None
            for candidate in ordered_candidates:
                try:
                    outer_predictor = fit_block_diagonal_metric(
                        design,
                        outcomes,
                        training_mask=outer_train,
                        regularization_strength=candidate[
                            "regularization_strength"
                        ],
                        margin=margin,
                        loss_function=candidate["loss_function"],
                        max_iter=max_iter,
                        fallback_solver=None,
                    )
                except RuntimeError:
                    continue
                if outer_predictor.converged:
                    selected = candidate
                    predictor = outer_predictor
                    break
            if selected is None or predictor is None:
                raise RuntimeError(
                    "No inner-ranked PSD configuration converged on outer training"
                )
            raw_scores = predictor.decision_function(design)
            scores = predictor.probability_score(design)
            train_metrics = _metrics(
                data,
                outer_train,
                scores[outer_train],
                outcomes[outer_train],
            )
            test_metrics = _metrics(
                data,
                outer_test,
                scores[outer_test],
                outcomes[outer_test],
            )
            raw_test_accuracy = _metrics(
                data,
                outer_test,
                raw_scores[outer_test],
                outcomes[outer_test],
            )["accuracy"]
            if test_metrics["accuracy"] != raw_test_accuracy:
                raise RuntimeError("Probability calibration changed metric accuracy")
            split_rows.append({
                "model": "block_diagonal_psd_metric_nested_tuned",
                "model_family": "large_margin_metric",
                "scenario": scenario,
                "condition": data.condition,
                "label": data.label,
                "split": split,
                "seed": split_seed,
                "inner_seed": inner_seed,
                "task_scope": "direct",
                "split_unit": "respondent",
                "interaction_mode": "within_attribute_psd_blocks",
                "attributes": "|".join(data.attributes),
                "attribute_count": len(data.attributes),
                "encoded_profile_features": sum(design.block_dimensions),
                "model_parameters": predictor.parameter_count,
                "loss_function": predictor.loss_function,
                "regularization_strength": predictor.regularization_strength,
                "regularization_selection": (
                    "inner respondent validation accuracy; log-loss tie break"
                ),
                "margin": margin,
                "confidence_scale": predictor.confidence_scale,
                "optimizer_converged": predictor.converged,
                "optimizer_iterations": predictor.iterations,
                "optimizer_solver": predictor.solver,
                "optimizer_status": predictor.solver_status,
                "objective_value": predictor.objective_value,
                "maximum_raw_psd_violation": predictor.maximum_raw_psd_violation,
                "minimum_block_eigenvalue": predictor.minimum_block_eigenvalue,
                "total_rows": len(data.frame),
                "total_respondents": int(np.unique(data.respondent_ids).size),
                "excluded_incomplete_rows": data.excluded_incomplete_rows,
                **{f"train_{key}": value for key, value in train_metrics.items()},
                **{f"test_{key}": value for key, value in test_metrics.items()},
            })
            for (attribute, first, second), weight in zip(
                predictor.feature_entries,
                predictor.weights,
            ):
                weight_rows.append({
                    "scenario": scenario,
                    "condition": data.condition,
                    "split": split,
                    "loss_function": predictor.loss_function,
                    "regularization_strength": predictor.regularization_strength,
                    "attribute": attribute,
                    "matrix_coordinate_1": first,
                    "matrix_coordinate_2": second,
                    "weight": float(weight),
                })
            for attribute_index, (attribute, categories) in enumerate(
                zip(data.attributes, predictor.categories)
            ):
                distances = predictor.category_distance_matrix(attribute_index)
                for first_index, first in enumerate(categories):
                    for second_index in range(first_index + 1, len(categories)):
                        distance_rows.append({
                            "scenario": scenario,
                            "condition": data.condition,
                            "split": split,
                            "attribute": attribute,
                            "category_1": first,
                            "category_2": categories[second_index],
                            "distance": float(distances[first_index, second_index]),
                        })

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    split_metrics = pd.DataFrame(split_rows)
    validation_metrics = pd.DataFrame(validation_rows)
    block_weights = pd.DataFrame(weight_rows)
    category_distances = pd.DataFrame(distance_rows)
    summary = _summary(split_metrics)
    diagnostics = split_metrics.groupby("scenario", as_index=False).agg(
        converged_splits=("optimizer_converged", "sum"),
        maximum_raw_psd_violation=("maximum_raw_psd_violation", "max"),
        minimum_block_eigenvalue=("minimum_block_eigenvalue", "min"),
    )
    summary = summary.merge(diagnostics, on="scenario", how="left")
    selections = (
        split_metrics.groupby(
            ["scenario", "loss_function", "regularization_strength"],
            as_index=False,
        )
        .size()
        .rename(columns={"size": "splits"})
    )
    paired_fixed, comparison_fixed = _compare_results(
        split_metrics,
        Path(fixed_results_path),
        "fixed_psd",
        test_fraction,
    )
    paired_bt, comparison_bt = _compare_results(
        split_metrics,
        Path(bt_results_path),
        "conditional_bt",
        test_fraction,
        interaction_mode="same_attribute",
    )
    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    validation_metrics.to_csv(
        destination / "inner_validation_metrics.csv",
        index=False,
    )
    block_weights.to_csv(destination / "block_weights.csv", index=False)
    category_distances.to_csv(
        destination / "category_distances.csv",
        index=False,
    )
    summary.to_csv(destination / "summary.csv", index=False)
    selections.to_csv(destination / "selection_counts.csv", index=False)
    paired_fixed.to_csv(
        destination / "paired_splits_vs_fixed_psd.csv",
        index=False,
    )
    comparison_fixed.to_csv(
        destination / "comparison_vs_fixed_psd.csv",
        index=False,
    )
    paired_bt.to_csv(
        destination / "paired_splits_vs_conditional_bt.csv",
        index=False,
    )
    comparison_bt.to_csv(
        destination / "comparison_vs_conditional_bt.csv",
        index=False,
    )
    metadata = {
        "model": "nested-tuned hinge-loss block-diagonal Mahalanobis metric",
        "loss_grid": list(loss_functions),
        "regularization_grid": list(regularization_grid),
        "selection_metric": (
            "inner respondent-held-out accuracy, with validation log loss "
            "as the first tie break"
        ),
        "inner_validation_fraction": inner_validation_fraction,
        "inner_split_unit": "respondent",
        "outer_test_fraction": test_fraction,
        "outer_split_unit": "respondent",
        "outer_test_used_for_selection": False,
        "margin": margin,
        "optimizer": "CVXPY with the open-source CLARABEL conic solver",
        "splits": split_count,
        "seed": seed,
        "fixed_psd_results": str(Path(fixed_results_path)),
        "conditional_bt_results": str(Path(bt_results_path)),
        "paired_inference": "Nadeau-Bengio corrected repeated-holdout t interval",
        "scenarios": scenario_metadata,
    }
    (destination / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    _write_report(
        summary,
        comparison_fixed,
        comparison_bt,
        selections,
        destination,
    )
    return {
        "output_dir": str(destination.resolve()),
        "split_rows": len(split_metrics),
        "validation_rows": len(validation_metrics),
        "summary": summary.to_dict("records"),
        "comparison_vs_fixed_psd": comparison_fixed.to_dict("records"),
        "comparison_vs_conditional_bt": comparison_bt.to_dict("records"),
        "selection_counts": selections.to_dict("records"),
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        type=Path,
        default=ANALYSIS_DIR / "data" / "comparisons.csv",
    )
    parser.add_argument("--output-dir", type=Path, default=HERE / "results_tuned")
    parser.add_argument(
        "--fixed-results",
        type=Path,
        default=HERE / "results" / "split_metrics.csv",
    )
    parser.add_argument(
        "--bt-results",
        type=Path,
        default=BRADLEY_TERRY_DIR / "results" / "split_metrics.csv",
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
    parser.add_argument(
        "--regularization-grid",
        nargs="+",
        type=float,
        default=list(DEFAULT_REGULARIZATION_GRID),
    )
    parser.add_argument(
        "--loss-functions",
        nargs="+",
        choices=list(LOSS_FUNCTIONS),
        default=list(LOSS_FUNCTIONS),
    )
    parser.add_argument("--margin", type=float, default=DEFAULT_MARGIN)
    parser.add_argument("--max-iter", type=int, default=500)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = _parse_args()
    result = run_experiment(
        comparisons_path=arguments.data,
        output_dir=arguments.output_dir,
        fixed_results_path=arguments.fixed_results,
        bt_results_path=arguments.bt_results,
        scenarios=tuple(arguments.scenarios),
        split_count=arguments.splits,
        test_fraction=arguments.test_fraction,
        inner_validation_fraction=arguments.inner_validation_fraction,
        seed=DEFAULT_SEED,
        regularization_grid=tuple(arguments.regularization_grid),
        loss_functions=tuple(arguments.loss_functions),
        margin=arguments.margin,
        max_iter=arguments.max_iter,
    )
    print(json.dumps(result, indent=2))
