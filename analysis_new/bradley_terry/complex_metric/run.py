"""Tune and evaluate richer cross-attribute metric learners."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
BRADLEY_TERRY_DIR = HERE.parent
ANALYSIS_DIR = BRADLEY_TERRY_DIR.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.complex_metric.model import (  # noqa: E402
    build_category_cross_design,
    build_category_metric_design,
    build_compact_category_cross_design,
    build_cubic_category_cross_design,
    build_quadratic_profile_design,
    fit_metric,
)
from bradley_terry.data import (  # noqa: E402
    SCENARIOS,
    load_scenario,
    respondent_split,
)
from bradley_terry.model import symmetric_accuracy  # noqa: E402
from bradley_terry.run import _metrics  # noqa: E402


DEFAULT_SEED = 20260719
DEFAULT_TEST_FRACTION = 0.15
DEFAULT_SPLITS = 20
DEFAULT_PENALTIES = (0.003, 0.01, 0.03)
MODEL_SPECS = {
    "category_metric": {
        "design": "category_metric",
        "nonnegative": False,
        "description": "Additive category-specific symmetric mismatch costs",
    },
    "nonnegative_category_metric": {
        "design": "category_metric",
        "nonnegative": True,
        "description": (
            "Nonnegative additive category-specific symmetric mismatch costs"
        ),
    },
    "quadratic_profile_metric": {
        "design": "quadratic_profile",
        "nonnegative": False,
        "description": "Full quadratic form over one-hot profile differences",
    },
    "compact_category_cross_metric": {
        "design": "compact_category_cross",
        "nonnegative": False,
        "description": "Category metric plus pairwise attribute interactions",
    },
    "cubic_category_cross_metric": {
        "design": "cubic_category_cross",
        "nonnegative": False,
        "description": (
            "Category metric plus pairwise and three-way attribute interactions"
        ),
    },
    "category_cross_metric": {
        "design": "category_cross",
        "nonnegative": False,
        "description": "Signed category-specific cross-attribute distance",
    },
    "nonnegative_category_cross_metric": {
        "design": "category_cross",
        "nonnegative": True,
        "l1_ratio": 0.0,
        "description": "Nonnegative category-specific cross-attribute distance",
    },
    "sparse_category_cross_metric": {
        "design": "category_cross",
        "nonnegative": False,
        "l1_ratio": 1.0,
        "description": "Sparse category-specific cross-attribute distance",
    },
}

for _specification in MODEL_SPECS.values():
    _specification.setdefault("l1_ratio", 0.0)


def _inner_participant_split(
    respondent_ids: np.ndarray,
    outer_train: np.ndarray,
    validation_fraction: float,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    train_ids = np.unique(respondent_ids[outer_train])
    shuffled = np.random.default_rng(seed).permutation(train_ids)
    validation_count = max(1, round(validation_fraction * len(shuffled)))
    validation_ids = set(shuffled[:validation_count])
    inner_validation = outer_train & np.fromiter(
        (respondent in validation_ids for respondent in respondent_ids),
        dtype=bool,
        count=len(respondent_ids),
    )
    inner_train = outer_train & ~inner_validation
    if (
        set(respondent_ids[inner_train])
        & set(respondent_ids[inner_validation])
    ):
        raise RuntimeError("Inner participant leakage detected")
    return inner_train, inner_validation


def _summary(split_metrics: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for (model, scenario), part in split_metrics.groupby(
        ["model", "scenario"], sort=False
    ):
        first = part.iloc[0]
        rows.append(
            {
                "model": model,
                "model_description": first["model_description"],
                "scenario": scenario,
                "condition": first["condition"],
                "label": first["label"],
                "attributes": first["attributes"],
                "model_parameters": int(first["model_parameters"]),
                "respondents": int(first["total_respondents"]),
                "comparisons": int(first["total_rows"]),
                "splits": len(part),
                "converged_splits": int(part["optimizer_converged"].sum()),
                "mean_train_accuracy": float(part["train_accuracy"].mean()),
                "sd_train_accuracy": float(part["train_accuracy"].std(ddof=1)),
                "mean_test_accuracy": float(part["test_accuracy"].mean()),
                "sd_test_accuracy": float(part["test_accuracy"].std(ddof=1)),
                "mean_generalization_gap": float(
                    (part["train_accuracy"] - part["test_accuracy"]).mean()
                ),
                "mean_test_log_loss": float(part["test_log_loss"].mean()),
                "mean_test_brier_score": float(
                    part["test_brier_score"].mean()
                ),
                "median_selected_penalty": float(
                    part["selected_regularization_strength"].median()
                ),
                "mean_fit_seconds": float(part["fit_seconds"].mean()),
            }
        )
    return pd.DataFrame(rows)


def _write_results(summary: pd.DataFrame, path: Path) -> None:
    lines = [
        "# Complex cross-attribute metric results",
        "",
        (
            "All hyperparameters are selected by an inner participant split "
            "inside each outer training partition. Outer test participants "
            "are never used for tuning."
        ),
        "",
        "| Model | Scenario | Parameters | Train accuracy | Test accuracy | Penalty |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        lines.append(
            f"| {row['model']} | {row['label']} | "
            f"{row['model_parameters']} | "
            f"{row['mean_train_accuracy']:.3f} | "
            f"{row['mean_test_accuracy']:.3f} | "
            f"{row['median_selected_penalty']:.3g} |"
        )
    lines.extend(
        [
            "",
            "Weighted L1 is the diagonal baseline in the consolidated "
            "`../predictive_models.csv` table.",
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
    penalties: tuple[float, ...] = DEFAULT_PENALTIES,
    models: tuple[str, ...] = tuple(MODEL_SPECS),
    max_iter: int = 600,
) -> dict:
    """Run nested-tuned complex metrics on participant-held-out splits."""
    if split_count <= 0:
        raise ValueError("split_count must be positive")
    if not penalties or any(value <= 0 for value in penalties):
        raise ValueError("Penalties must be positive")
    unknown_scenarios = [value for value in scenarios if value not in SCENARIOS]
    unknown_models = [value for value in models if value not in MODEL_SPECS]
    if unknown_scenarios:
        raise ValueError(f"Unknown scenarios: {unknown_scenarios}")
    if unknown_models:
        raise ValueError(f"Unknown models: {unknown_models}")

    split_rows: list[dict] = []
    validation_rows: list[dict] = []
    scenario_metadata: dict[str, dict] = {}
    builders = {
        "category_metric": build_category_metric_design,
        "compact_category_cross": build_compact_category_cross_design,
        "cubic_category_cross": build_cubic_category_cross_design,
        "quadratic_profile": build_quadratic_profile_design,
        "category_cross": build_category_cross_design,
    }
    for scenario in scenarios:
        data = load_scenario(comparisons_path, scenario, task_scope="direct")
        participant, candidate_a, candidate_b, outcomes = data.profiles()
        category_profiles = pd.concat(
            [participant, candidate_a, candidate_b],
            ignore_index=True,
        )
        required_designs = {
            MODEL_SPECS[model]["design"] for model in models
        }
        designs = {
            name: builders[name](
                participant,
                candidate_a,
                candidate_b,
                data.attributes,
                category_profiles,
            )
            for name in required_designs
        }
        scenario_metadata[scenario] = {
            "condition": data.condition,
            "attributes": list(data.attributes),
            "rows": len(data.frame),
            "respondents": int(np.unique(data.respondent_ids).size),
            "design_dimensions": {
                name: len(design.feature_names)
                for name, design in designs.items()
            },
        }
        for split in range(split_count):
            split_seed = seed + split
            outer_train, outer_test = respondent_split(
                data,
                test_fraction=test_fraction,
                seed=split_seed,
            )
            inner_train, inner_validation = _inner_participant_split(
                data.respondent_ids,
                outer_train,
                validation_fraction=test_fraction,
                seed=split_seed + 100_000,
            )
            for model_name in models:
                spec = MODEL_SPECS[model_name]
                design = designs[spec["design"]]
                candidates: list[tuple[float, float]] = []
                for penalty in penalties:
                    started = time.perf_counter()
                    predictor = fit_metric(
                        design,
                        outcomes,
                        inner_train,
                        regularization_strength=penalty,
                        nonnegative=bool(spec["nonnegative"]),
                        l1_ratio=float(spec["l1_ratio"]),
                        max_iter=max_iter,
                    )
                    scores = predictor.decision_function(design)
                    validation_accuracy, _ = symmetric_accuracy(
                        outcomes[inner_validation],
                        scores[inner_validation],
                    )
                    candidates.append((validation_accuracy, penalty))
                    validation_rows.append(
                        {
                            "model": model_name,
                            "scenario": scenario,
                            "outer_split": split,
                            "seed": split_seed,
                            "regularization_strength": penalty,
                            "inner_train_rows": int(inner_train.sum()),
                            "inner_validation_rows": int(
                                inner_validation.sum()
                            ),
                            "inner_validation_accuracy": validation_accuracy,
                            "optimizer_converged": predictor.converged,
                            "optimizer_iterations": predictor.iterations,
                            "fit_seconds": time.perf_counter() - started,
                        }
                    )
                # Accuracy is the requested target. Prefer the stronger
                # regularizer when candidates tie exactly.
                _, selected_penalty = max(candidates, key=lambda item: item)
                started = time.perf_counter()
                predictor = fit_metric(
                    design,
                    outcomes,
                    outer_train,
                    regularization_strength=selected_penalty,
                    nonnegative=bool(spec["nonnegative"]),
                    l1_ratio=float(spec["l1_ratio"]),
                    max_iter=max_iter,
                )
                scores = predictor.decision_function(design)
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
                split_rows.append(
                    {
                        "model": model_name,
                        "model_family": "complex_metric",
                        "model_description": spec["description"],
                        "scenario": scenario,
                        "condition": data.condition,
                        "label": data.label,
                        "split": split,
                        "seed": split_seed,
                        "task_scope": "direct",
                        "split_unit": "respondent",
                        "design_mode": design.mode,
                        "nonnegative_coefficients": bool(
                            spec["nonnegative"]
                        ),
                        "l1_ratio": float(spec["l1_ratio"]),
                        "attributes": "|".join(data.attributes),
                        "model_parameters": predictor.parameter_count,
                        "selected_regularization_strength": (
                            selected_penalty
                        ),
                        "optimizer_converged": predictor.converged,
                        "optimizer_iterations": predictor.iterations,
                        "fit_seconds": time.perf_counter() - started,
                        "total_rows": len(data.frame),
                        "total_respondents": int(
                            np.unique(data.respondent_ids).size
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

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    split_metrics = pd.DataFrame(split_rows)
    inner_validation = pd.DataFrame(validation_rows)
    summary = _summary(split_metrics)
    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    inner_validation.to_csv(
        destination / "inner_validation_metrics.csv",
        index=False,
    )
    summary.to_csv(destination / "summary.csv", index=False)
    metadata = {
        "models": MODEL_SPECS,
        "formula": "score(a,b|p) = D(p,b) - D(p,a)",
        "candidate_cost": "D(p,c) = w' phi(p,c)",
        "regularization": "nested participant-held-out selection",
        "regularization_candidates": list(penalties),
        "selection_metric": "inner validation comparison accuracy",
        "outer_split_unit": "respondent",
        "inner_split_unit": "respondent",
        "test_fraction": test_fraction,
        "splits": split_count,
        "seed": seed,
        "task_scope": "direct",
        "scenarios": scenario_metadata,
    }
    (destination / "metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    _write_results(summary, destination / "RESULTS.md")
    return {
        "output_dir": str(destination.resolve()),
        "summary": summary.to_dict("records"),
        "split_rows": len(split_metrics),
        "inner_validation_rows": len(inner_validation),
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
    parser.add_argument(
        "--models",
        nargs="+",
        choices=list(MODEL_SPECS),
        default=list(MODEL_SPECS),
    )
    parser.add_argument("--splits", type=int, default=DEFAULT_SPLITS)
    parser.add_argument("--test-fraction", type=float, default=0.15)
    parser.add_argument(
        "--penalties",
        nargs="+",
        type=float,
        default=list(DEFAULT_PENALTIES),
    )
    parser.add_argument("--max-iter", type=int, default=600)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = _parse_args()
    result = run_experiment(
        comparisons_path=arguments.data,
        output_dir=arguments.output_dir,
        scenarios=tuple(arguments.scenarios),
        split_count=arguments.splits,
        test_fraction=arguments.test_fraction,
        penalties=tuple(arguments.penalties),
        models=tuple(arguments.models),
        max_iter=arguments.max_iter,
    )
    print(json.dumps(result, indent=2))
