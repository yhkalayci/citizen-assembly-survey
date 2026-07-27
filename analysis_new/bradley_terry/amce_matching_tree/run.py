"""Evaluate the AMCE-ordered participant-matching decision tree."""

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

from bradley_terry.amce_matching_tree.model import (  # noqa: E402
    AmceMatchingTreeTrainer,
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


def _depth_rows(
    scenario: str,
    condition: str,
    split: int,
    partition: str,
    decision_ranks: np.ndarray,
    attribute_order: tuple[str, ...],
) -> list[dict]:
    rows: list[dict] = []
    total = len(decision_ranks)
    for rank, attribute in enumerate(attribute_order, start=1):
        count = int(np.sum(decision_ranks == rank))
        rows.append(
            {
                "scenario": scenario,
                "condition": condition,
                "split": split,
                "partition": partition,
                "rank": rank,
                "attribute": attribute,
                "resolved_rows": count,
                "resolved_share": count / total,
            }
        )
    unresolved = int(np.sum(decision_ranks == 0))
    rows.append(
        {
            "scenario": scenario,
            "condition": condition,
            "split": split,
            "partition": partition,
            "rank": 0,
            "attribute": "unresolved",
            "resolved_rows": unresolved,
            "resolved_share": unresolved / total,
        }
    )
    return rows


def _write_results(
    summary: pd.DataFrame,
    order_summary: pd.DataFrame,
    path: Path,
) -> None:
    lines = [
        "# AMCE-ordered participant-matching tree",
        "",
        (
            "Within every respondent-held-out split, mismatch AMCEs are "
            "estimated from training responses only and attributes are sorted "
            "by decreasing absolute AMCE. The predictor chooses at the first "
            "attribute where exactly one candidate matches the participant."
        ),
        "",
        "| Scenario | Train accuracy | Test accuracy | Unresolved test share |",
        "|---|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        lines.append(
            f"| {row['label']} | {row['mean_train_accuracy']:.3f} | "
            f"{row['mean_test_accuracy']:.3f} | "
            f"{row['mean_test_unresolved_share']:.3f} |"
        )
    lines.extend(["", "## Mean training-AMCE order", ""])
    for scenario, part in order_summary.groupby("scenario", sort=False):
        label = summary.loc[
            summary["scenario"] == scenario,
            "label",
        ].iloc[0]
        ordered = part.sort_values("mean_rank")
        order_text = ", ".join(
            (
                f"{row.attribute.replace('_', ' ')} "
                f"(|AMCE|={row.mean_magnitude:.3f})"
            )
            for row in ordered.itertuples()
        )
        lines.append(f"- **{label}:** {order_text}")
    lines.append("")
    path.write_text("\n".join(lines))


def run_experiment(
    comparisons_path: str | Path = ANALYSIS_DIR / "data" / "comparisons.csv",
    output_dir: str | Path = HERE / "results",
    scenarios: tuple[str, ...] = tuple(SCENARIOS),
    split_count: int = DEFAULT_SPLITS,
    test_fraction: float = DEFAULT_TEST_FRACTION,
    seed: int = DEFAULT_SEED,
) -> dict:
    """Fit training-only AMCE orders and evaluate held-out participants."""
    if split_count <= 0:
        raise ValueError("split_count must be positive")
    unknown = [scenario for scenario in scenarios if scenario not in SCENARIOS]
    if unknown:
        raise ValueError(f"Unknown scenarios: {unknown}")
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    split_rows: list[dict] = []
    order_rows: list[dict] = []
    depth_rows: list[dict] = []
    metadata_scenarios: dict[str, dict] = {}
    for scenario in scenarios:
        data = load_scenario(comparisons_path, scenario, task_scope="direct")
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
            predictor = AmceMatchingTreeTrainer(data.attributes).fit(
                participant_train,
                a_train,
                b_train,
                y_train,
                data.respondent_ids[train_mask],
            )
            participant_test, a_test, b_test, y_test = data.profiles(test_mask)
            train_directions, train_ranks = predictor.directions(
                participant_train,
                a_train,
                b_train,
            )
            test_directions, test_ranks = predictor.directions(
                participant_test,
                a_test,
                b_test,
            )
            train_scores = (
                train_directions.astype(float) * predictor.confidence_scale
            )
            test_scores = (
                test_directions.astype(float) * predictor.confidence_scale
            )
            train_metrics = _metrics(
                data,
                train_mask,
                train_scores,
                y_train,
            )
            test_metrics = _metrics(data, test_mask, test_scores, y_test)
            split_rows.append(
                {
                    "model": "amce_matching_tree",
                    "scenario": scenario,
                    "condition": data.condition,
                    "label": data.label,
                    "split": split,
                    "seed": split_seed,
                    "task_scope": "direct",
                    "interaction_mode": "ordered_unique_match",
                    "attributes": "|".join(data.attributes),
                    "attribute_count": len(data.attributes),
                    "encoded_profile_features": len(data.attributes),
                    "model_parameters": len(data.attributes),
                    "confidence_scale": predictor.confidence_scale,
                    "total_rows": len(data.frame),
                    "total_respondents": int(
                        np.unique(data.respondent_ids).size
                    ),
                    "excluded_incomplete_rows": data.excluded_incomplete_rows,
                    "train_unresolved_share": float(
                        np.mean(train_ranks == 0)
                    ),
                    "test_unresolved_share": float(
                        np.mean(test_ranks == 0)
                    ),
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
            for row in predictor.amce_table.to_dict("records"):
                order_rows.append(
                    {
                        "scenario": scenario,
                        "condition": data.condition,
                        "split": split,
                        "seed": split_seed,
                        **row,
                    }
                )
            depth_rows.extend(
                _depth_rows(
                    scenario,
                    data.condition,
                    split,
                    "train",
                    train_ranks,
                    predictor.attribute_order,
                )
            )
            depth_rows.extend(
                _depth_rows(
                    scenario,
                    data.condition,
                    split,
                    "test",
                    test_ranks,
                    predictor.attribute_order,
                )
            )
            if split == 0:
                metadata_scenarios[scenario] = {
                    "condition": data.condition,
                    "label": data.label,
                    "attributes": list(data.attributes),
                    "rows": len(data.frame),
                    "respondents": int(
                        np.unique(data.respondent_ids).size
                    ),
                }

    split_metrics = pd.DataFrame(split_rows)
    attribute_orders = pd.DataFrame(order_rows)
    decision_depths = pd.DataFrame(depth_rows)
    order_summary = (
        attribute_orders.groupby(
            ["scenario", "condition", "attribute"],
            as_index=False,
        )
        .agg(
            mean_estimate=("estimate", "mean"),
            mean_magnitude=("magnitude", "mean"),
            mean_rank=("rank", "mean"),
            sd_rank=("rank", "std"),
            min_rank=("rank", "min"),
            max_rank=("rank", "max"),
            top_rank_splits=("rank", lambda values: int((values == 1).sum())),
        )
        .sort_values(["scenario", "mean_rank", "attribute"])
        .reset_index(drop=True)
    )
    summary = _summary(split_metrics)
    unresolved = split_metrics.groupby("scenario", as_index=False).agg(
        mean_train_unresolved_share=("train_unresolved_share", "mean"),
        mean_test_unresolved_share=("test_unresolved_share", "mean"),
        mean_confidence_scale=("confidence_scale", "mean"),
    )
    summary = summary.merge(unresolved, on="scenario", how="left")

    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    attribute_orders.to_csv(
        destination / "attribute_orders.csv",
        index=False,
    )
    order_summary.to_csv(
        destination / "attribute_order_summary.csv",
        index=False,
    )
    decision_depths.to_csv(
        destination / "decision_depths.csv",
        index=False,
    )
    summary.to_csv(destination / "summary.csv", index=False)
    metadata = {
        "model": "AMCE-ordered participant-matching decision tree",
        "amce_estimator": (
            "respondent-level mismatch selection-rate difference"
        ),
        "attribute_order": "decreasing absolute training AMCE",
        "decision_rule": (
            "first attribute where exactly one candidate matches participant"
        ),
        "unresolved_rule": "symmetric probability tie; half accuracy credit",
        "probability_scale": (
            "one nonnegative scalar fitted on training responses; does not "
            "change tree choices"
        ),
        "split_unit": "respondent",
        "test_fraction": test_fraction,
        "splits": split_count,
        "seed": seed,
        "task_scope": "direct",
        "comparisons_path": str(Path(comparisons_path).resolve()),
        "scenarios": metadata_scenarios,
    }
    (destination / "metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    _write_results(
        summary,
        order_summary,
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
        default=HERE / "results",
    )
    parser.add_argument(
        "--scenarios",
        nargs="+",
        choices=list(SCENARIOS),
        default=list(SCENARIOS),
    )
    parser.add_argument("--splits", type=int, default=DEFAULT_SPLITS)
    parser.add_argument("--test-fraction", type=float, default=0.15)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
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
    )
    print(json.dumps(result, indent=2))
