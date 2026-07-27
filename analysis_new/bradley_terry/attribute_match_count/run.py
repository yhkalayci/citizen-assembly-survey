"""Evaluate unweighted participant-candidate attribute match counts."""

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

from bradley_terry.attribute_match_count.model import (  # noqa: E402
    AttributeMatchCountTrainer,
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


def _write_results(summary: pd.DataFrame, path: Path) -> None:
    lines = [
        "# Attribute-match-count model",
        "",
        (
            "Each candidate receives one point for every visible attribute "
            "matching the participant. The candidate with the higher count is "
            "selected; equal counts are symmetric ties."
        ),
        "",
        "| Scenario | Train accuracy | Test accuracy | Test tie share |",
        "|---|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        lines.append(
            f"| {row['label']} | {row['mean_train_accuracy']:.3f} | "
            f"{row['mean_test_accuracy']:.3f} | "
            f"{row['mean_test_tie_share']:.3f} |"
        )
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
    """Evaluate the fixed count rule on participant-held-out splits."""
    if split_count <= 0:
        raise ValueError("split_count must be positive")
    unknown = [scenario for scenario in scenarios if scenario not in SCENARIOS]
    if unknown:
        raise ValueError(f"Unknown scenarios: {unknown}")
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    split_rows: list[dict] = []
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
            predictor = AttributeMatchCountTrainer(data.attributes).fit(
                participant_train,
                a_train,
                b_train,
                y_train,
            )
            participant_test, a_test, b_test, y_test = data.profiles(test_mask)
            train_a_count, train_b_count, _ = predictor.counts(
                participant_train,
                a_train,
                b_train,
            )
            test_a_count, test_b_count, _ = predictor.counts(
                participant_test,
                a_test,
                b_test,
            )
            train_scores = predictor.decision_function(
                participant_train,
                a_train,
                b_train,
            )
            test_scores = predictor.decision_function(
                participant_test,
                a_test,
                b_test,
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
                    "model": "attribute_match_count",
                    "scenario": scenario,
                    "condition": data.condition,
                    "label": data.label,
                    "split": split,
                    "seed": split_seed,
                    "task_scope": "direct",
                    "interaction_mode": "equal_attribute_match_count",
                    "attributes": "|".join(data.attributes),
                    "attribute_count": len(data.attributes),
                    "encoded_profile_features": len(data.attributes),
                    "model_parameters": 0,
                    "confidence_scale": predictor.confidence_scale,
                    "total_rows": len(data.frame),
                    "total_respondents": int(
                        np.unique(data.respondent_ids).size
                    ),
                    "excluded_incomplete_rows": data.excluded_incomplete_rows,
                    "train_tie_share": float(
                        np.mean(train_a_count == train_b_count)
                    ),
                    "test_tie_share": float(
                        np.mean(test_a_count == test_b_count)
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
    summary = _summary(split_metrics)
    ties = split_metrics.groupby("scenario", as_index=False).agg(
        mean_train_tie_share=("train_tie_share", "mean"),
        mean_test_tie_share=("test_tie_share", "mean"),
        mean_confidence_scale=("confidence_scale", "mean"),
    )
    summary = summary.merge(ties, on="scenario", how="left")
    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    summary.to_csv(destination / "summary.csv", index=False)
    metadata = {
        "model": "unweighted attribute match count",
        "decision_rule": (
            "choose candidate with more participant-matching visible attributes"
        ),
        "tie_rule": "symmetric probability tie; half accuracy credit",
        "probability_scale": (
            "one nonnegative scalar fitted on training responses; does not "
            "change count-rule choices"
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
