"""Evaluate the hinge-loss block-diagonal metric against conditional BT."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats


HERE = Path(__file__).resolve().parent
BRADLEY_TERRY_DIR = HERE.parent
ANALYSIS_DIR = BRADLEY_TERRY_DIR.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.block_diagonal_metric.model import (  # noqa: E402
    build_block_diagonal_design,
    fit_block_diagonal_metric,
)
from bradley_terry.data import (  # noqa: E402
    SCENARIOS,
    load_scenario,
    respondent_split,
)
from bradley_terry.run import _metrics, _summary  # noqa: E402


DEFAULT_SEED = 20260719
DEFAULT_TEST_FRACTION = 0.15
DEFAULT_SPLITS = 20
DEFAULT_REGULARIZATION = 0.001
DEFAULT_MARGIN = 1.0


def _corrected_paired_test(
    differences: pd.Series,
    test_fraction: float,
) -> dict[str, float | int]:
    values = differences.to_numpy(float)
    count = len(values)
    mean = float(values.mean())
    standard_deviation = float(values.std(ddof=1))
    train_fraction = 1.0 - test_fraction
    correction = 1.0 / count + test_fraction / train_fraction
    standard_error = float(np.sqrt(correction * standard_deviation ** 2))
    critical = float(stats.t.ppf(0.975, count - 1))
    statistic = mean / standard_error if standard_error > 0 else np.inf
    p_value = (
        float(2 * stats.t.sf(abs(statistic), count - 1))
        if standard_error > 0
        else float(mean == 0.0)
    )
    return {
        "splits": count,
        "mean_difference": mean,
        "corrected_standard_error": standard_error,
        "ci_low": mean - critical * standard_error,
        "ci_high": mean + critical * standard_error,
        "two_sided_p_value": p_value,
        "wins": int((values > 1e-12).sum()),
        "ties": int((np.abs(values) <= 1e-12).sum()),
        "losses": int((values < -1e-12).sum()),
    }


def _comparison(
    metric_rows: pd.DataFrame,
    bt_path: Path,
    test_fraction: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    bt = pd.read_csv(bt_path)
    bt = bt[
        (bt["task_scope"] == "direct")
        & (bt["interaction_mode"] == "same_attribute")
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
    missing = [column for column in required if column not in bt]
    if missing:
        raise ValueError(f"Conditional BT results are missing columns: {missing}")
    merged = metric_rows.merge(
        bt[required],
        on=["scenario", "split", "seed"],
        suffixes=("_metric", "_bt"),
        validate="one_to_one",
    )
    if len(merged) != len(metric_rows):
        raise RuntimeError("Metric and conditional BT splits do not align")
    for column in ("test_rows", "test_respondents"):
        if not (
            merged[f"{column}_metric"].to_numpy()
            == merged[f"{column}_bt"].to_numpy()
        ).all():
            raise RuntimeError(f"Metric and BT {column} differ on shared splits")
    merged["accuracy_difference"] = (
        merged["test_accuracy_metric"] - merged["test_accuracy_bt"]
    )
    merged["respondent_accuracy_difference"] = (
        merged["test_respondent_accuracy_metric"]
        - merged["test_respondent_accuracy_bt"]
    )
    summary_rows: list[dict] = []
    for scenario, part in merged.groupby("scenario", sort=False):
        test = _corrected_paired_test(
            part["test_respondent_accuracy_metric"]
            - part["test_respondent_accuracy_bt"],
            test_fraction,
        )
        summary_rows.append({
            "scenario": scenario,
            "metric_mean_accuracy": float(part["test_respondent_accuracy_metric"].mean()),
            "conditional_bt_mean_accuracy": float(part["test_respondent_accuracy_bt"].mean()),
            **test,
        })
    return merged, pd.DataFrame(summary_rows)


def _write_report(
    metric_summary: pd.DataFrame,
    comparison: pd.DataFrame,
    destination: Path,
) -> None:
    comparison_by_scenario = comparison.set_index("scenario")
    lines = [
        "# Hinge-loss block-diagonal metric versus conditional BT",
        "",
        (
            "Both models use the same direct choices and the same 20 "
            "respondent-held-out 85/15 splits. The metric learns one PSD "
            "Mahalanobis block per attribute and fixes every cross-attribute "
            "matrix entry to zero."
        ),
        "",
        "| Scenario | Parameters | Metric train | Metric test | Conditional BT test | Metric − BT | Corrected 95% CI | Wins/ties/losses |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in metric_summary.to_dict("records"):
        paired = comparison_by_scenario.loc[row["scenario"]]
        lines.append(
            f"| {row['label']} | {row['model_parameters']} | "
            f"{row['mean_train_accuracy']:.3f} | "
            f"{row['mean_test_accuracy']:.3f} | "
            f"{paired['conditional_bt_mean_accuracy']:.3f} | "
            f"{paired['mean_difference']:+.3f} | "
            f"[{paired['ci_low']:+.3f}, {paired['ci_high']:+.3f}] | "
            f"{int(paired['wins'])}/{int(paired['ties'])}/{int(paired['losses'])} |"
        )
    lines.extend([
        "",
        (
            "Paired intervals use the Nadeau–Bengio repeated-holdout "
            "correction and compare respondent-level accuracy within the "
            "observed datasets."
        ),
        "",
        (
            "The block metric is symmetric and distance-based. Conditional BT "
            "can additionally learn directional candidate desirability and "
            "asymmetric respondent-value–candidate-value effects."
        ),
        "",
    ])
    (destination / "RESULTS.md").write_text("\n".join(lines))


def run_experiment(
    comparisons_path: str | Path = ANALYSIS_DIR / "data" / "comparisons.csv",
    output_dir: str | Path = HERE / "results",
    bt_results_path: str | Path = BRADLEY_TERRY_DIR / "results" / "split_metrics.csv",
    scenarios: tuple[str, ...] = tuple(SCENARIOS),
    split_count: int = DEFAULT_SPLITS,
    test_fraction: float = DEFAULT_TEST_FRACTION,
    seed: int = DEFAULT_SEED,
    regularization_strength: float = DEFAULT_REGULARIZATION,
    margin: float = DEFAULT_MARGIN,
    max_iter: int = 500,
) -> dict:
    if split_count <= 0:
        raise ValueError("split_count must be positive")
    unknown = [scenario for scenario in scenarios if scenario not in SCENARIOS]
    if unknown:
        raise ValueError(f"Unknown scenarios: {unknown}")
    split_rows: list[dict] = []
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
            "categories": {
                attribute: list(categories)
                for attribute, categories in zip(data.attributes, design.categories)
            },
            "block_sizes": list(design.block_sizes),
            "block_dimensions": list(design.block_dimensions),
            "parameters": design.parameter_count,
            "rows": len(data.frame),
            "respondents": int(np.unique(data.respondent_ids).size),
        }
        for split in range(split_count):
            split_seed = seed + split
            train_mask, test_mask = respondent_split(
                data,
                test_fraction=test_fraction,
                seed=split_seed,
            )
            predictor = fit_block_diagonal_metric(
                design,
                outcomes,
                training_mask=train_mask,
                regularization_strength=regularization_strength,
                margin=margin,
                max_iter=max_iter,
            )
            raw_scores = predictor.decision_function(design)
            calibrated_scores = predictor.probability_score(design)
            train_metrics = _metrics(
                data,
                train_mask,
                calibrated_scores[train_mask],
                outcomes[train_mask],
            )
            test_metrics = _metrics(
                data,
                test_mask,
                calibrated_scores[test_mask],
                outcomes[test_mask],
            )
            raw_train_accuracy = _metrics(
                data,
                train_mask,
                raw_scores[train_mask],
                outcomes[train_mask],
            )["accuracy"]
            raw_test_accuracy = _metrics(
                data,
                test_mask,
                raw_scores[test_mask],
                outcomes[test_mask],
            )["accuracy"]
            if (
                train_metrics["accuracy"] != raw_train_accuracy
                or test_metrics["accuracy"] != raw_test_accuracy
            ):
                raise RuntimeError("Probability calibration changed metric accuracy")
            split_rows.append({
                "model": "block_diagonal_metric_hinge",
                "model_family": "large_margin_metric",
                "scenario": scenario,
                "condition": data.condition,
                "label": data.label,
                "split": split,
                "seed": split_seed,
                "task_scope": "direct",
                "split_unit": "respondent",
                "interaction_mode": "within_attribute_psd_blocks",
                "attributes": "|".join(data.attributes),
                "attribute_count": len(data.attributes),
                "encoded_profile_features": sum(design.block_dimensions),
                "model_parameters": predictor.parameter_count,
                "regularization_strength": regularization_strength,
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
                    "attribute": attribute,
                    "category_1": first,
                    "category_2": second,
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
    block_weights = pd.DataFrame(weight_rows)
    category_distances = pd.DataFrame(distance_rows)
    distance_summary = category_distances.groupby(
        ["scenario", "condition", "attribute", "category_1", "category_2"],
        as_index=False,
    ).agg(
        mean_distance=("distance", "mean"),
        sd_distance=("distance", "std"),
        splits=("split", "count"),
    )
    summary = _summary(split_metrics)
    diagnostics = split_metrics.groupby("scenario", as_index=False).agg(
        converged_splits=("optimizer_converged", "sum"),
        mean_objective=("objective_value", "mean"),
        mean_confidence_scale=("confidence_scale", "mean"),
        maximum_raw_psd_violation=("maximum_raw_psd_violation", "max"),
        minimum_block_eigenvalue=("minimum_block_eigenvalue", "min"),
    )
    summary = summary.merge(diagnostics, on="scenario", how="left")
    paired_splits, comparison = _comparison(
        split_metrics,
        Path(bt_results_path),
        test_fraction,
    )
    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    block_weights.to_csv(destination / "block_weights.csv", index=False)
    category_distances.to_csv(destination / "category_distances.csv", index=False)
    distance_summary.to_csv(destination / "category_distance_summary.csv", index=False)
    summary.to_csv(destination / "summary.csv", index=False)
    paired_splits.to_csv(destination / "paired_split_comparison.csv", index=False)
    comparison.to_csv(destination / "comparison_vs_conditional_bt.csv", index=False)
    metadata = {
        "model": "hinge-loss block-diagonal Mahalanobis metric",
        "distance": (
            "square root of the sum of within-attribute quadratic forms"
        ),
        "complete_matrix": "block diagonal; one PSD block per visible attribute",
        "cross_attribute_weights": "fixed to zero",
        "constraints": (
            "each symmetric within-attribute matrix is positive semidefinite"
        ),
        "score": "D_squared(p,candidate2)-D_squared(p,candidate1)",
        "objective": (
            "mean max(0, margin - signed_choice*score) "
            "+ alpha/2 sum_h ||M_h||_F^2"
        ),
        "regularization_strength": regularization_strength,
        "margin": margin,
        "optimizer": "CVXPY with the open-source CLARABEL conic solver",
        "task_scope": "direct",
        "split_unit": "respondent",
        "splits": split_count,
        "test_fraction": test_fraction,
        "seed": seed,
        "tie_rule": "exact metric ties receive half accuracy credit",
        "probability_diagnostics": (
            "training-only positive scalar calibration; cannot change hard choices"
        ),
        "comparison_model": "conditional BT with same-attribute blocks and C=1",
        "comparison_results": str(Path(bt_results_path)),
        "paired_inference": "Nadeau-Bengio corrected repeated-holdout t interval",
        "scenarios": scenario_metadata,
    }
    (destination / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    _write_report(summary, comparison, destination)
    return {
        "output_dir": str(destination.resolve()),
        "split_rows": len(split_metrics),
        "summary": summary.to_dict("records"),
        "comparison": comparison.to_dict("records"),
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
        "--regularization-strength",
        type=float,
        default=DEFAULT_REGULARIZATION,
    )
    parser.add_argument("--margin", type=float, default=DEFAULT_MARGIN)
    parser.add_argument("--max-iter", type=int, default=500)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = _parse_args()
    result = run_experiment(
        comparisons_path=arguments.data,
        output_dir=arguments.output_dir,
        bt_results_path=arguments.bt_results,
        scenarios=tuple(arguments.scenarios),
        split_count=arguments.splits,
        test_fraction=arguments.test_fraction,
        seed=DEFAULT_SEED,
        regularization_strength=arguments.regularization_strength,
        margin=arguments.margin,
        max_iter=arguments.max_iter,
    )
    print(json.dumps(result, indent=2))
