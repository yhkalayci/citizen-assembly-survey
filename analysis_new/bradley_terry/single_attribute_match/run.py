"""Evaluate party- and climate-match rules with random fallback."""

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
from bradley_terry.run import _metrics, _summary  # noqa: E402
from bradley_terry.single_attribute_match.model import (  # noqa: E402
    SingleAttributeMatchTrainer,
)


DEFAULT_SEED = 20260719
DEFAULT_TEST_FRACTION = 0.15
DEFAULT_SPLITS = 20
FOCAL_MODELS = {
    "party_match_else_random": "political_alignment",
    "climate_match_else_random": "climate_concern",
}


def _model_summary(split_metrics: pd.DataFrame) -> pd.DataFrame:
    parts: list[pd.DataFrame] = []
    for model, part in split_metrics.groupby("model", sort=False):
        summary = _summary(part)
        summary.insert(0, "model", model)
        random_share = part.groupby("scenario", as_index=False).agg(
            mean_train_random_fallback_share=(
                "train_random_fallback_share",
                "mean",
            ),
            mean_test_random_fallback_share=(
                "test_random_fallback_share",
                "mean",
            ),
            mean_confidence_scale=("confidence_scale", "mean"),
        )
        parts.append(summary.merge(random_share, on="scenario", how="left"))
    return pd.concat(parts, ignore_index=True)


def _write_results(summary: pd.DataFrame, path: Path) -> None:
    lines = [
        "# Single-attribute match with random fallback",
        "",
        (
            "Each model chooses the candidate uniquely matching the "
            "participant on its focal cue. All other comparisons receive a "
            "50/50 random prediction, evaluated by exact half credit."
        ),
        "",
        "| Model | Scenario | Train accuracy | Test accuracy | Random fallback |",
        "|---|---|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        lines.append(
            f"| {row['model']} | {row['label']} | "
            f"{row['mean_train_accuracy']:.3f} | "
            f"{row['mean_test_accuracy']:.3f} | "
            f"{row['mean_test_random_fallback_share']:.3f} |"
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
    """Evaluate both focal match rules on the shared participant splits."""
    if split_count <= 0:
        raise ValueError("split_count must be positive")
    unknown = [scenario for scenario in scenarios if scenario not in SCENARIOS]
    if unknown:
        raise ValueError(f"Unknown scenarios: {unknown}")
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    split_rows: list[dict] = []
    scenario_metadata: dict[str, dict] = {}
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
            participant_test, a_test, b_test, y_test = data.profiles(test_mask)
            for model, attribute in FOCAL_MODELS.items():
                predictor = SingleAttributeMatchTrainer(attribute).fit(
                    participant_train,
                    a_train,
                    b_train,
                    y_train,
                )
                train_directions = predictor.directions(
                    participant_train,
                    a_train,
                    b_train,
                )
                test_directions = predictor.directions(
                    participant_test,
                    a_test,
                    b_test,
                )
                train_scores = (
                    train_directions.astype(float)
                    * predictor.confidence_scale
                )
                test_scores = (
                    test_directions.astype(float)
                    * predictor.confidence_scale
                )
                train_metrics = _metrics(
                    data,
                    train_mask,
                    train_scores,
                    y_train,
                )
                test_metrics = _metrics(
                    data,
                    test_mask,
                    test_scores,
                    y_test,
                )
                split_rows.append(
                    {
                        "model": model,
                        "scenario": scenario,
                        "condition": data.condition,
                        "label": data.label,
                        "split": split,
                        "seed": split_seed,
                        "task_scope": "direct",
                        "interaction_mode": (
                            f"unique_{attribute}_match_else_random"
                        ),
                        "focal_attribute": attribute,
                        "focal_attribute_available": (
                            predictor.attribute_available
                        ),
                        "attributes": "|".join(data.attributes),
                        "attribute_count": len(data.attributes),
                        "encoded_profile_features": 1,
                        "model_parameters": 0,
                        "confidence_scale": predictor.confidence_scale,
                        "total_rows": len(data.frame),
                        "total_respondents": int(
                            np.unique(data.respondent_ids).size
                        ),
                        "excluded_incomplete_rows": (
                            data.excluded_incomplete_rows
                        ),
                        "train_random_fallback_share": float(
                            np.mean(train_directions == 0)
                        ),
                        "test_random_fallback_share": float(
                            np.mean(test_directions == 0)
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
                scenario_metadata[scenario] = {
                    "condition": data.condition,
                    "label": data.label,
                    "attributes": list(data.attributes),
                    "rows": len(data.frame),
                    "respondents": int(
                        np.unique(data.respondent_ids).size
                    ),
                }

    split_metrics = pd.DataFrame(split_rows)
    summary = _model_summary(split_metrics)
    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    summary.to_csv(destination / "summary.csv", index=False)
    metadata = {
        "models": FOCAL_MODELS,
        "decision_rule": (
            "choose unique focal-attribute participant match; otherwise 50/50"
        ),
        "random_evaluation": (
            "expected random accuracy represented by symmetric ties and half "
            "credit, avoiding Monte Carlo noise"
        ),
        "split_unit": "respondent",
        "test_fraction": test_fraction,
        "splits": split_count,
        "seed": seed,
        "task_scope": "direct",
        "comparisons_path": str(Path(comparisons_path).resolve()),
        "scenarios": scenario_metadata,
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
