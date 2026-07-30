"""Evaluate a large-margin weighted-Lp metric on shared respondent splits."""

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
from bradley_terry.large_margin_l1.model import (  # noqa: E402
    build_l1_design,
    fit_large_margin_l1,
)
from bradley_terry.run import _metrics, _summary  # noqa: E402


DEFAULT_SEED = 20260719
DEFAULT_TEST_FRACTION = 0.15
DEFAULT_SPLITS = 20
DEFAULT_REGULARIZATION = 0.01
DEFAULT_MARGIN = 1.0


def _write_results(
    summary: pd.DataFrame,
    path: Path,
    distance_power: int = 1,
) -> None:
    metric_label = f"L{distance_power}"
    lines = [
        f"# Large-margin weighted-{metric_label} metric",
        "",
        (
            f"This is the backup manuscript's order-aware nonnegative weighted-{metric_label} "
            "metric, fitted with margin-one hinge loss and alpha=0.01 L2 "
            "regularization."
        ),
        "",
        "| Scenario | Parameters | Train accuracy | Test accuracy | Gap |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        lines.append(
            f"| {row['label']} | {row['model_parameters']} | "
            f"{row['mean_train_accuracy']:.3f} | "
            f"{row['mean_test_accuracy']:.3f} | "
            f"{row['mean_generalization_gap']:.3f} |"
        )
    lines.extend(
        [
            "",
            (
                "Hard predictions compare metric distances directly. A separate "
                "training-only scalar calibrates probabilities for registry "
                "diagnostics and cannot change accuracy."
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
    regularization_strength: float = DEFAULT_REGULARIZATION,
    margin: float = DEFAULT_MARGIN,
    max_iter: int = 3000,
    distance_power: int = 1,
    model_name: str = "large_margin_l1",
    design_builder=build_l1_design,
    model_fitter=fit_large_margin_l1,
) -> dict:
    """Fit and evaluate all requested participant-held-out scenarios."""
    if split_count <= 0:
        raise ValueError("split_count must be positive")
    if distance_power not in (1, 2):
        raise ValueError("distance_power must be 1 or 2")
    unknown = [scenario for scenario in scenarios if scenario not in SCENARIOS]
    if unknown:
        raise ValueError(f"Unknown scenarios: {unknown}")

    split_rows: list[dict] = []
    weight_rows: list[dict] = []
    scenario_metadata: dict[str, dict] = {}
    for scenario in scenarios:
        data = load_scenario(comparisons_path, scenario, task_scope="direct")
        participant, candidate_1, candidate_2, outcomes = data.profiles()
        design = design_builder(
            participant,
            candidate_1,
            candidate_2,
            data.attributes,
        )
        scenario_metadata[scenario] = {
            "condition": data.condition,
            "label": data.label,
            "attributes": list(data.attributes),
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
            predictor = model_fitter(
                design,
                outcomes,
                training_mask=train_mask,
                regularization_strength=regularization_strength,
                margin=margin,
                max_iter=max_iter,
            )
            raw_scores = predictor.decision_function(design)
            probability_scores = predictor.probability_score(design)
            train_metrics = _metrics(
                data,
                train_mask,
                probability_scores[train_mask],
                outcomes[train_mask],
            )
            test_metrics = _metrics(
                data,
                test_mask,
                probability_scores[test_mask],
                outcomes[test_mask],
            )
            # The probability calibration is strictly positive and therefore
            # must preserve every hard metric prediction and exact tie.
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

            split_rows.append(
                {
                    "model": model_name,
                    "model_family": "large_margin_metric",
                    "scenario": scenario,
                    "condition": data.condition,
                    "label": data.label,
                    "split": split,
                    "seed": split_seed,
                    "task_scope": "direct",
                    "split_unit": "respondent",
                    "interaction_mode": (
                        f"order_aware_weighted_l{distance_power}_hinge"
                    ),
                    "attributes": "|".join(data.attributes),
                    "attribute_count": len(data.attributes),
                    "encoded_profile_features": len(data.attributes),
                    "model_parameters": len(data.attributes),
                    "regularization_strength": regularization_strength,
                    "margin": margin,
                    "confidence_scale": predictor.confidence_scale,
                    "optimizer_converged": predictor.converged,
                    "optimizer_iterations": predictor.iterations,
                    "objective_value": predictor.objective_value,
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
            weight_total = float(predictor.weights.sum())
            for attribute, weight in zip(data.attributes, predictor.weights):
                weight_rows.append(
                    {
                        "model": model_name,
                        "scenario": scenario,
                        "condition": data.condition,
                        "split": split,
                        "seed": split_seed,
                        "attribute": attribute,
                        "weight": float(weight),
                        "normalized_weight": (
                            float(weight / weight_total)
                            if weight_total > 0
                            else 0.0
                        ),
                    }
                )

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    split_metrics = pd.DataFrame(split_rows)
    weights = pd.DataFrame(weight_rows)
    summary = _summary(split_metrics)
    diagnostics = split_metrics.groupby("scenario", as_index=False).agg(
        converged_splits=("optimizer_converged", "sum"),
        mean_objective=("objective_value", "mean"),
        mean_confidence_scale=("confidence_scale", "mean"),
    )
    summary = summary.merge(diagnostics, on="scenario", how="left")
    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    weights.to_csv(destination / "weights.csv", index=False)
    summary.to_csv(destination / "summary.csv", index=False)
    metadata = {
        "model": (
            f"large-margin nonnegative weighted-L{distance_power} metric"
        ),
        "source_specification": "aaai_backup/sections/structural-analysis.tex",
        "distance_power": distance_power,
        "distance": (
            (
                "normalized ordinal gap for age, education, and climate concern; "
                "zero-one mismatch otherwise"
            )
            if distance_power == 1
            else (
                "squared normalized ordinal gap for age, education, and climate "
                "concern; squared zero-one mismatch otherwise (unchanged)"
            )
        ),
        "score": "D(p,c2)-D(p,c1)",
        "objective": (
            "mean max(0, margin - winner_distance_advantage) "
            "+ alpha/2 ||w||_2^2"
        ),
        "regularization_strength": regularization_strength,
        "margin": margin,
        "weight_constraint": "componentwise nonnegative",
        "optimizer": (
            "SciPy SLSQP on the reduced convex hinge objective from zero and "
            "one initializations; best converged objective retained"
        ),
        "max_iterations": max_iter,
        "task_scope": "direct",
        "split_unit": "respondent",
        "splits": split_count,
        "test_fraction": test_fraction,
        "seed": seed,
        "tie_rule": "exact distance ties receive half accuracy credit",
        "probability_diagnostics": (
            "training-only positive scalar calibration; not part of the metric "
            "choice rule"
        ),
        "scenarios": scenario_metadata,
    }
    (destination / "metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    _write_results(
        summary,
        destination / "RESULTS.md",
        distance_power=distance_power,
    )
    return {
        "output_dir": str(destination.resolve()),
        "split_rows": len(split_metrics),
        "summary": summary.to_dict("records"),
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
    parser.add_argument(
        "--regularization-strength",
        type=float,
        default=DEFAULT_REGULARIZATION,
    )
    parser.add_argument("--margin", type=float, default=DEFAULT_MARGIN)
    parser.add_argument("--max-iter", type=int, default=3000)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = _parse_args()
    result = run_experiment(
        comparisons_path=arguments.data,
        output_dir=arguments.output_dir,
        scenarios=tuple(arguments.scenarios),
        split_count=arguments.splits,
        test_fraction=arguments.test_fraction,
        regularization_strength=arguments.regularization_strength,
        margin=arguments.margin,
        max_iter=arguments.max_iter,
    )
    print(json.dumps(result, indent=2))
