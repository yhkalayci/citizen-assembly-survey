"""Nested evaluation of a PSD metric with directional skew residuals."""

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

from bradley_terry.block_diagonal_metric.directed_model import (  # noqa: E402
    build_directed_metric_design,
    fit_directed_metric,
)
from bradley_terry.block_diagonal_metric.run import (  # noqa: E402
    DEFAULT_MARGIN,
    DEFAULT_SEED,
    DEFAULT_SPLITS,
    DEFAULT_TEST_FRACTION,
)
from bradley_terry.block_diagonal_metric.run_tuned import (  # noqa: E402
    DEFAULT_INNER_VALIDATION_FRACTION,
    _compare_results,
)
from bradley_terry.data import (  # noqa: E402
    SCENARIOS,
    load_scenario,
    respondent_split,
)
from bradley_terry.run import _metrics, _summary  # noqa: E402
from bradley_terry.run_full_tuned import participant_subset_split  # noqa: E402


DEFAULT_METRIC_REGULARIZATION_GRID = (
    0.0003,
    0.001,
    0.003,
    0.01,
    0.03,
    0.1,
)
DEFAULT_SKEW_REGULARIZATION_RATIOS = (0.3, 1.0, 3.0, 10.0)
DEFAULT_LOSS = "squared_hinge"


def _write_report(
    summary: pd.DataFrame,
    pure_comparison: pd.DataFrame,
    bt_comparison: pd.DataFrame,
    selections: pd.DataFrame,
    destination: Path,
) -> None:
    pure = pure_comparison.set_index("scenario")
    bt = bt_comparison.set_index("scenario")
    lines = [
        "# Directed PSD metric versus conditional BT",
        "",
        (
            "The model combines a PSD distance block and a skew-symmetric "
            "directional residual within each attribute. It has exactly the "
            "same number of parameters as same-attribute conditional BT. "
            "Metric and skew penalties are selected using only an inner "
            "respondent-held-out partition."
        ),
        "",
        "| Scenario | Directed metric | Pure PSD | Conditional BT | Directed − pure (95% CI) | Directed − BT (95% CI) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        scenario = row["scenario"]
        pure_row = pure.loc[scenario]
        bt_row = bt.loc[scenario]
        lines.append(
            f"| {row['label']} | {row['mean_test_accuracy']:.3f} | "
            f"{pure_row['pure_tuned_psd_mean_accuracy']:.3f} | "
            f"{bt_row['conditional_bt_mean_accuracy']:.3f} | "
            f"{pure_row['mean_difference']:+.3f} "
            f"[{pure_row['ci_low']:+.3f}, {pure_row['ci_high']:+.3f}] | "
            f"{bt_row['mean_difference']:+.3f} "
            f"[{bt_row['ci_low']:+.3f}, {bt_row['ci_high']:+.3f}] |"
        )
    lines.extend([
        "",
        "## Selected penalties",
        "",
        "| Scenario | Metric alpha | Skew alpha | Splits selected |",
        "|---|---:|---:|---:|",
    ])
    for row in selections.to_dict("records"):
        lines.append(
            f"| {row['scenario']} | {row['metric_regularization']:.4g} | "
            f"{row['skew_regularization']:.4g} | {row['splits']} |"
        )
    lines.extend([
        "",
        (
            "All models use the same direct choices and outer respondent "
            "splits. Paired intervals use the Nadeau–Bengio "
            "repeated-holdout correction."
        ),
        "",
    ])
    (destination / "RESULTS.md").write_text("\n".join(lines))


def run_experiment(
    comparisons_path: str | Path = ANALYSIS_DIR / "data" / "comparisons.csv",
    output_dir: str | Path = HERE / "results_directed",
    pure_results_path: str | Path = HERE / "results_tuned" / "split_metrics.csv",
    bt_results_path: str | Path = BRADLEY_TERRY_DIR / "results" / "split_metrics.csv",
    scenarios: tuple[str, ...] = tuple(SCENARIOS),
    split_count: int = DEFAULT_SPLITS,
    test_fraction: float = DEFAULT_TEST_FRACTION,
    inner_validation_fraction: float = DEFAULT_INNER_VALIDATION_FRACTION,
    seed: int = DEFAULT_SEED,
    metric_regularization_grid: tuple[float, ...] = (
        DEFAULT_METRIC_REGULARIZATION_GRID
    ),
    skew_regularization_ratios: tuple[float, ...] = (
        DEFAULT_SKEW_REGULARIZATION_RATIOS
    ),
    loss_function: str = DEFAULT_LOSS,
    margin: float = DEFAULT_MARGIN,
    max_iter: int = 500,
) -> dict:
    if split_count <= 0:
        raise ValueError("split_count must be positive")
    if (
        not metric_regularization_grid
        or any(value <= 0 for value in metric_regularization_grid)
    ):
        raise ValueError("Metric regularization grid must be positive")
    if (
        not skew_regularization_ratios
        or any(value <= 0 for value in skew_regularization_ratios)
    ):
        raise ValueError("Skew regularization ratios must be positive")
    unknown = [scenario for scenario in scenarios if scenario not in SCENARIOS]
    if unknown:
        raise ValueError(f"Unknown scenarios: {unknown}")
    metric_regularization_grid = tuple(
        sorted(set(float(value) for value in metric_regularization_grid))
    )
    skew_regularization_ratios = tuple(
        sorted(set(float(value) for value in skew_regularization_ratios))
    )

    split_rows: list[dict] = []
    validation_rows: list[dict] = []
    metric_weight_rows: list[dict] = []
    skew_weight_rows: list[dict] = []
    scenario_metadata: dict[str, dict] = {}
    for scenario in scenarios:
        data = load_scenario(comparisons_path, scenario, task_scope="direct")
        participant, candidate_a, candidate_b, outcomes = data.profiles()
        category_profiles = pd.concat(
            [participant, candidate_a, candidate_b],
            ignore_index=True,
        )
        design = build_directed_metric_design(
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
            "metric_parameters": design.metric_parameter_count,
            "skew_parameters": design.skew_parameter_count,
            "total_parameters": design.parameter_count,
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
            for metric_regularization in metric_regularization_grid:
                for ratio in skew_regularization_ratios:
                    skew_regularization = metric_regularization * ratio
                    try:
                        predictor = fit_directed_metric(
                            design,
                            outcomes,
                            training_mask=inner_fit,
                            metric_regularization=metric_regularization,
                            skew_regularization=skew_regularization,
                            margin=margin,
                            loss_function=loss_function,
                            max_iter=max_iter,
                        )
                    except RuntimeError as error:
                        failed = {
                            "scenario": scenario,
                            "condition": data.condition,
                            "split": split,
                            "outer_seed": split_seed,
                            "inner_seed": inner_seed,
                            "loss_function": loss_function,
                            "metric_regularization": metric_regularization,
                            "skew_regularization": skew_regularization,
                            "skew_ratio": ratio,
                            "validation_accuracy": np.nan,
                            "validation_log_loss": np.nan,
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
                        "metric_regularization": metric_regularization,
                        "skew_regularization": skew_regularization,
                        "skew_ratio": ratio,
                        "validation_accuracy": validation["respondent_accuracy"],
                        "validation_log_loss": validation["log_loss"],
                        "optimizer_status": predictor.solver_status,
                        "optimizer_converged": predictor.converged,
                        "optimizer_iterations": predictor.iterations,
                    }
                    candidates.append(candidate)
                    validation_rows.append(candidate)
            ordered = sorted(
                (
                    candidate
                    for candidate in candidates
                    if candidate["optimizer_converged"]
                ),
                key=lambda row: (
                    -row["validation_accuracy"],
                    row["validation_log_loss"],
                    row["metric_regularization"]
                    + row["skew_regularization"],
                ),
            )
            selected = None
            predictor = None
            for candidate in ordered:
                try:
                    outer_predictor = fit_directed_metric(
                        design,
                        outcomes,
                        training_mask=outer_train,
                        metric_regularization=candidate[
                            "metric_regularization"
                        ],
                        skew_regularization=candidate["skew_regularization"],
                        margin=margin,
                        loss_function=loss_function,
                        max_iter=max_iter,
                    )
                except RuntimeError:
                    continue
                if outer_predictor.converged:
                    selected = candidate
                    predictor = outer_predictor
                    break
            if selected is None or predictor is None:
                raise RuntimeError("No directed metric configuration converged")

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
            if raw_test_accuracy != test_metrics["accuracy"]:
                raise RuntimeError("Calibration changed directed metric accuracy")
            split_rows.append({
                "model": "directed_block_diagonal_psd_metric",
                "model_family": "metric_plus_directional_residual",
                "scenario": scenario,
                "condition": data.condition,
                "label": data.label,
                "split": split,
                "seed": split_seed,
                "inner_seed": inner_seed,
                "task_scope": "direct",
                "split_unit": "respondent",
                "interaction_mode": "within_attribute_psd_plus_skew_blocks",
                "attributes": "|".join(data.attributes),
                "attribute_count": len(data.attributes),
                "encoded_profile_features": sum(
                    design.metric.block_dimensions
                ),
                "metric_parameters": predictor.metric_parameter_count,
                "skew_parameters": predictor.skew_parameter_count,
                "model_parameters": predictor.parameter_count,
                "loss_function": predictor.loss_function,
                "metric_regularization": predictor.metric_regularization,
                "skew_regularization": predictor.skew_regularization,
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
            for entry, weight in zip(
                predictor.metric_feature_entries,
                predictor.metric_weights,
            ):
                metric_weight_rows.append({
                    "scenario": scenario,
                    "condition": data.condition,
                    "split": split,
                    "attribute": entry[0],
                    "matrix_coordinate_1": entry[1],
                    "matrix_coordinate_2": entry[2],
                    "weight": float(weight),
                })
            for entry, weight in zip(
                predictor.skew_entries,
                predictor.skew_weights,
            ):
                skew_weight_rows.append({
                    "scenario": scenario,
                    "condition": data.condition,
                    "split": split,
                    "attribute": entry[0],
                    "category_1": entry[1],
                    "category_2": entry[2],
                    "weight_1_to_2": float(weight),
                    "weight_2_to_1": float(-weight),
                })

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    split_metrics = pd.DataFrame(split_rows)
    validation_metrics = pd.DataFrame(validation_rows)
    metric_weights = pd.DataFrame(metric_weight_rows)
    skew_weights = pd.DataFrame(skew_weight_rows)
    summary = _summary(split_metrics)
    diagnostics = split_metrics.groupby("scenario", as_index=False).agg(
        converged_splits=("optimizer_converged", "sum"),
        maximum_raw_psd_violation=("maximum_raw_psd_violation", "max"),
        minimum_block_eigenvalue=("minimum_block_eigenvalue", "min"),
    )
    summary = summary.merge(diagnostics, on="scenario", how="left")
    selections = (
        split_metrics.groupby(
            ["scenario", "metric_regularization", "skew_regularization"],
            as_index=False,
        )
        .size()
        .rename(columns={"size": "splits"})
    )
    paired_pure, comparison_pure = _compare_results(
        split_metrics,
        Path(pure_results_path),
        "pure_tuned_psd",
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
    metric_weights.to_csv(destination / "metric_block_weights.csv", index=False)
    skew_weights.to_csv(destination / "skew_residual_weights.csv", index=False)
    summary.to_csv(destination / "summary.csv", index=False)
    selections.to_csv(destination / "selection_counts.csv", index=False)
    paired_pure.to_csv(
        destination / "paired_splits_vs_pure_tuned_psd.csv",
        index=False,
    )
    comparison_pure.to_csv(
        destination / "comparison_vs_pure_tuned_psd.csv",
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
        "model": "block-diagonal PSD metric plus skew-symmetric residual",
        "cost": "squared Mahalanobis distance plus directional skew residual",
        "metric_constraints": "one PSD matrix per visible attribute",
        "residual_constraints": (
            "one skew-symmetric zero-diagonal matrix per visible attribute"
        ),
        "cross_attribute_entries": "fixed to zero",
        "loss_function": loss_function,
        "metric_regularization_grid": list(metric_regularization_grid),
        "skew_regularization_ratios": list(skew_regularization_ratios),
        "selection_metric": (
            "inner respondent-held-out accuracy, with validation log loss tie break"
        ),
        "outer_test_used_for_selection": False,
        "inner_validation_fraction": inner_validation_fraction,
        "outer_test_fraction": test_fraction,
        "splits": split_count,
        "seed": seed,
        "comparison_capacity": (
            "directed metric and same-attribute conditional BT have equal "
            "parameter counts in every scenario"
        ),
        "pure_psd_results": str(Path(pure_results_path)),
        "conditional_bt_results": str(Path(bt_results_path)),
        "scenarios": scenario_metadata,
    }
    (destination / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    _write_report(
        summary,
        comparison_pure,
        comparison_bt,
        selections,
        destination,
    )
    return {
        "output_dir": str(destination.resolve()),
        "split_rows": len(split_metrics),
        "validation_rows": len(validation_metrics),
        "summary": summary.to_dict("records"),
        "comparison_vs_pure_tuned_psd": comparison_pure.to_dict("records"),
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
    parser.add_argument("--output-dir", type=Path, default=HERE / "results_directed")
    parser.add_argument(
        "--pure-results",
        type=Path,
        default=HERE / "results_tuned" / "split_metrics.csv",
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
        "--metric-regularization-grid",
        nargs="+",
        type=float,
        default=list(DEFAULT_METRIC_REGULARIZATION_GRID),
    )
    parser.add_argument(
        "--skew-regularization-ratios",
        nargs="+",
        type=float,
        default=list(DEFAULT_SKEW_REGULARIZATION_RATIOS),
    )
    parser.add_argument("--loss-function", default=DEFAULT_LOSS)
    parser.add_argument("--margin", type=float, default=DEFAULT_MARGIN)
    parser.add_argument("--max-iter", type=int, default=500)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = _parse_args()
    result = run_experiment(
        comparisons_path=arguments.data,
        output_dir=arguments.output_dir,
        pure_results_path=arguments.pure_results,
        bt_results_path=arguments.bt_results,
        scenarios=tuple(arguments.scenarios),
        split_count=arguments.splits,
        test_fraction=arguments.test_fraction,
        inner_validation_fraction=arguments.inner_validation_fraction,
        seed=DEFAULT_SEED,
        metric_regularization_grid=tuple(
            arguments.metric_regularization_grid
        ),
        skew_regularization_ratios=tuple(
            arguments.skew_regularization_ratios
        ),
        loss_function=arguments.loss_function,
        margin=arguments.margin,
        max_iter=arguments.max_iter,
    )
    print(json.dumps(result, indent=2))
