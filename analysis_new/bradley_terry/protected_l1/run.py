"""Evaluate task-specific protected Weighted L1 models."""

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

from bradley_terry.legacy_metric import _metrics  # noqa: E402
from bradley_terry.protected_l1.model import (  # noqa: E402
    ProtectedL1Trainer,
)
from ca_analysis.config import CONDITIONS  # noqa: E402
from ca_analysis.structural import (  # noqa: E402
    build_choice_data,
    respondent_splits,
)


DEFAULT_SEED = 20260719
DEFAULT_TEST_FRACTION = 0.15
DEFAULT_SPLITS = 20
MODEL_SPECS = {
    "general": {
        "model": "party_protected_l1",
        "condition": "general_with_party",
        "label": "General assembly",
        "focal_attribute": "political_alignment",
    },
    "climate": {
        "model": "climate_protected_l1",
        "condition": "climate_without_party",
        "label": "Climate assembly",
        "focal_attribute": "climate_concern",
    },
    "climate_with_party": {
        "model": "party_protected_l1",
        "condition": "climate_with_party",
        "label": "Climate assembly with party",
        "focal_attribute": "political_alignment",
    },
}


def _summarize(split_metrics: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for (model, scenario), part in split_metrics.groupby(
        ["model", "scenario"], sort=False
    ):
        first = part.iloc[0]
        rows.append(
            {
                "model": model,
                "scenario": scenario,
                "condition": first["condition"],
                "label": first["label"],
                "focal_attribute": first["focal_attribute"],
                "attributes": first["attributes"],
                "model_parameters": int(first["model_parameters"]),
                "respondents": int(first["total_respondents"]),
                "comparisons": int(first["total_rows"]),
                "splits": len(part),
                "mean_train_accuracy": float(part["train_accuracy"].mean()),
                "sd_train_accuracy": float(part["train_accuracy"].std(ddof=1)),
                "mean_test_accuracy": float(part["test_accuracy"].mean()),
                "sd_test_accuracy": float(part["test_accuracy"].std(ddof=1)),
                "mean_test_protected_share": float(
                    part["test_protected_share"].mean()
                ),
                "mean_test_overridden_share": float(
                    part["test_overridden_share"].mean()
                ),
            }
        )
    return pd.DataFrame(rows)


def _write_results(summary: pd.DataFrame, path: Path) -> None:
    lines = [
        "# Protected Weighted L1 results",
        "",
        (
            "A unique participant match on the protected attribute selects "
            "that candidate. All other comparisons use the unchanged "
            "Weighted L1 prediction."
        ),
        "",
        "| Model | Scenario | Train accuracy | Test accuracy | Protected share |",
        "|---|---|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        lines.append(
            f"| {row['model']} | {row['label']} | "
            f"{row['mean_train_accuracy']:.3f} | "
            f"{row['mean_test_accuracy']:.3f} | "
            f"{row['mean_test_protected_share']:.3f} |"
        )
    lines.append("")
    path.write_text("\n".join(lines))


def run_experiment(
    comparisons_path: str | Path = ANALYSIS_DIR / "data" / "comparisons.csv",
    output_dir: str | Path = HERE / "results",
    scenarios: tuple[str, ...] = tuple(MODEL_SPECS),
    split_count: int = DEFAULT_SPLITS,
    test_fraction: float = DEFAULT_TEST_FRACTION,
) -> dict:
    """Evaluate protected L1 using the shared participant-held-out splits."""
    if split_count <= 0:
        raise ValueError("split_count must be positive")
    unknown = [scenario for scenario in scenarios if scenario not in MODEL_SPECS]
    if unknown:
        raise ValueError(f"Unsupported protected-L1 scenarios: {unknown}")

    frame = pd.read_csv(comparisons_path, keep_default_na=False)
    split_rows: list[dict] = []
    weight_rows: list[dict] = []
    for scenario in scenarios:
        spec = MODEL_SPECS[scenario]
        features = list(CONDITIONS[spec["condition"]]["attributes"])
        data = build_choice_data(frame, spec["condition"], features)
        direct = data.task_types == "pairwise"
        for split, train_respondents, test_respondents in respondent_splits(
            data,
            split_count,
            test_fraction,
        ):
            train_mask = train_respondents & direct
            test_mask = test_respondents & direct
            predictor = ProtectedL1Trainer(spec["focal_attribute"]).fit(
                data,
                train_mask,
            )
            base_scores = predictor.base_scores(data)
            protected_scores = predictor.decision_function(data)
            directions = predictor.directions(data)
            base_sign = np.sign(base_scores)
            protected = directions != 0
            overridden = protected & (base_sign != directions)
            train = _metrics(data, protected_scores, train_mask)
            test = _metrics(data, protected_scores, test_mask)
            split_rows.append(
                {
                    "model": spec["model"],
                    "model_family": "protected_weighted_l1",
                    "scenario": scenario,
                    "condition": spec["condition"],
                    "label": spec["label"],
                    "split": split,
                    "seed": DEFAULT_SEED + split,
                    "task_scope": "direct",
                    "split_unit": "respondent",
                    "interaction_mode": "unique_focal_match_else_weighted_l1",
                    "focal_attribute": spec["focal_attribute"],
                    "attributes": "|".join(features),
                    "model_parameters": len(features),
                    "total_rows": int(direct.sum()),
                    "total_respondents": int(
                        np.unique(data.respondent_ids[direct]).size
                    ),
                    "train_protected_share": float(
                        protected[train_mask].mean()
                    ),
                    "test_protected_share": float(
                        protected[test_mask].mean()
                    ),
                    "train_overridden_share": float(
                        overridden[train_mask].mean()
                    ),
                    "test_overridden_share": float(
                        overridden[test_mask].mean()
                    ),
                    **{f"train_{key}": value for key, value in train.items()},
                    **{f"test_{key}": value for key, value in test.items()},
                }
            )
            for attribute, weight in zip(features, predictor.weights):
                weight_rows.append(
                    {
                        "model": spec["model"],
                        "scenario": scenario,
                        "split": split,
                        "seed": DEFAULT_SEED + split,
                        "attribute": attribute,
                        "weight": float(weight),
                    }
                )

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    split_metrics = pd.DataFrame(split_rows)
    weights = pd.DataFrame(weight_rows)
    summary = _summarize(split_metrics)
    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    weights.to_csv(destination / "weights.csv", index=False)
    summary.to_csv(destination / "summary.csv", index=False)
    metadata = {
        "models_by_scenario": {
            scenario: {
                "model": spec["model"],
                "focal_attribute": spec["focal_attribute"],
            }
            for scenario, spec in MODEL_SPECS.items()
            if scenario in scenarios
        },
        "decision_rule": (
            "choose a unique protected-attribute match; otherwise use the "
            "unchanged Weighted L1 score"
        ),
        "weighted_l1_penalty": 0.01,
        "split_unit": "respondent",
        "test_fraction": test_fraction,
        "splits": split_count,
        "seed": DEFAULT_SEED,
        "task_scope": "direct",
        "joint_task": (
            "protect political alignment first; otherwise use the full "
            "joint-task Weighted L1 metric, including climate concern"
        ),
    }
    (destination / "metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    _write_results(summary, destination / "RESULTS.md")
    return {
        "output_dir": str(destination.resolve()),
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
        choices=list(MODEL_SPECS),
        default=list(MODEL_SPECS),
    )
    parser.add_argument("--splits", type=int, default=DEFAULT_SPLITS)
    parser.add_argument("--test-fraction", type=float, default=0.15)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = _parse_args()
    result = run_experiment(
        comparisons_path=arguments.data,
        output_dir=arguments.output_dir,
        scenarios=tuple(arguments.scenarios),
        split_count=arguments.splits,
        test_fraction=arguments.test_fraction,
    )
    print(json.dumps(result, indent=2))
