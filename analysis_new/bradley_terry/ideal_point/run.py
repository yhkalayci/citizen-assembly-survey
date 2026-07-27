"""Train and evaluate attribute-informed ideal-point models."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit


HERE = Path(__file__).resolve().parent
BRADLEY_TERRY_DIR = HERE.parent
ANALYSIS_DIR = BRADLEY_TERRY_DIR.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.data import (  # noqa: E402
    SCENARIOS,
    ChoiceDataset,
    load_scenario,
    respondent_split,
)
from bradley_terry.ideal_point.model import IdealPointTrainer  # noqa: E402
from bradley_terry.model import symmetric_accuracy  # noqa: E402


DEFAULT_SEED = 20260719
DEFAULT_TEST_FRACTION = 0.15
DEFAULT_SPLITS = 20
DEFAULT_LATENT_DIM = 2
DEFAULT_REGULARIZATION = 1e-3


def expected_calibration_error(
    y: np.ndarray,
    probabilities: np.ndarray,
    bins: int = 10,
) -> float:
    """Return fixed-width expected calibration error."""
    observed = np.asarray(y, dtype=float)
    predicted = np.asarray(probabilities, dtype=float)
    if observed.shape != predicted.shape or observed.ndim != 1:
        raise ValueError("y and probabilities must be aligned vectors")
    if bins <= 0:
        raise ValueError("bins must be positive")
    edges = np.linspace(0.0, 1.0, bins + 1)
    memberships = np.minimum(np.searchsorted(edges, predicted, side="right") - 1, bins - 1)
    memberships = np.maximum(memberships, 0)
    ece = 0.0
    for bin_index in range(bins):
        selected = memberships == bin_index
        if selected.any():
            ece += float(selected.mean()) * abs(
                float(predicted[selected].mean()) - float(observed[selected].mean())
            )
    return ece


def _metrics(
    data: ChoiceDataset,
    mask: np.ndarray,
    scores: np.ndarray,
    y: np.ndarray,
) -> dict[str, float | int]:
    accuracy, correctness = symmetric_accuracy(y, scores)
    probabilities = expit(scores)
    respondent_accuracy = (
        pd.DataFrame(
            {
                "respondent_id": data.respondent_ids[mask],
                "correct": correctness,
            }
        )
        .groupby("respondent_id")["correct"]
        .mean()
    )
    signed_outcome = 2 * y - 1
    return {
        "accuracy": accuracy,
        "respondent_accuracy": float(respondent_accuracy.mean()),
        "log_loss": float(np.logaddexp(0.0, -signed_outcome * scores).mean()),
        "brier_score": float(np.square(probabilities - y).mean()),
        "ece_10": expected_calibration_error(y, probabilities, bins=10),
        "rows": int(mask.sum()),
        "respondents": int(len(respondent_accuracy)),
        "ties": int(np.isclose(scores, 0.0, atol=1e-12, rtol=0.0).sum()),
        "candidate1_share": float(y.mean()),
        "majority_side_accuracy": float(max(y.mean(), 1.0 - y.mean())),
    }


def _summary(split_metrics: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for scenario, part in split_metrics.groupby("scenario", sort=False):
        first = part.iloc[0]
        rows.append(
            {
                "scenario": scenario,
                "condition": first["condition"],
                "label": first["label"],
                "task_scope": first["task_scope"],
                "latent_dim": int(first["latent_dim"]),
                "attributes": first["attributes"],
                "attribute_count": int(first["attribute_count"]),
                "encoded_profile_features": int(first["encoded_profile_features"]),
                "model_parameters": int(first["model_parameters"]),
                "respondents": int(first["total_respondents"]),
                "comparisons": int(first["total_rows"]),
                "splits": len(part),
                "converged_splits": int(part["optimizer_success"].sum()),
                "mean_train_accuracy": float(part["train_accuracy"].mean()),
                "sd_train_accuracy": float(part["train_accuracy"].std(ddof=1)),
                "mean_test_accuracy": float(part["test_accuracy"].mean()),
                "sd_test_accuracy": float(part["test_accuracy"].std(ddof=1)),
                "mean_generalization_gap": float(
                    (part["train_accuracy"] - part["test_accuracy"]).mean()
                ),
                "mean_train_log_loss": float(part["train_log_loss"].mean()),
                "mean_test_log_loss": float(part["test_log_loss"].mean()),
                "mean_train_brier_score": float(part["train_brier_score"].mean()),
                "mean_test_brier_score": float(part["test_brier_score"].mean()),
                "mean_train_ece_10": float(part["train_ece_10"].mean()),
                "mean_test_ece_10": float(part["test_ece_10"].mean()),
                "mean_test_majority_side_accuracy": float(
                    part["test_majority_side_accuracy"].mean()
                ),
            }
        )
    return pd.DataFrame(rows)


def _write_results_markdown(
    summary: pd.DataFrame,
    metadata: dict,
    path: Path,
) -> None:
    lines = [
        "# Attribute-informed ideal-point results",
        "",
        (
            f"Models use {metadata['splits']} reproducible respondent-held-out "
            f"splits ({metadata['train_fraction']:.0%} train / "
            f"{metadata['test_fraction']:.0%} test)."
        ),
        "",
        "| Scenario | k | Train accuracy | Test accuracy | Test log loss | Test Brier | Test ECE-10 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        lines.append(
            f"| {row['label']} | {row['latent_dim']} | "
            f"{row['mean_train_accuracy']:.3f} | "
            f"{row['mean_test_accuracy']:.3f} | "
            f"{row['mean_test_log_loss']:.3f} | "
            f"{row['mean_test_brier_score']:.3f} | "
            f"{row['mean_test_ece_10']:.3f} |"
        )
    lines.extend(
        [
            "",
            "## Specification",
            "",
            (
                "- Utility: `-||p-q||^2 + gamma'x`, with `p=zA` and `q=xC`; "
                "participant and candidate maps are linear."
            ),
            (
                f"- Latent dimension fixed in advance at `k={metadata['latent_dim']}`; "
                "there is no test-set model selection."
            ),
            (
                "- Participant positions use observed categorical attributes only; "
                "respondent IDs are never model inputs."
            ),
            (
                "- Shared reference-category one-hot vocabulary from all outcome-free "
                "scenario profiles; parameters use training comparisons only."
            ),
            (
                f"- L2 penalty `{metadata['regularization_strength']}`; deterministic "
                "SciPy L-BFGS with analytic gradients."
            ),
            "- Task scope: direct randomized pairwise comparisons.",
            "- Split unit: respondent; no respondent appears in both partitions.",
            (
                "- Accuracy is comparison-level; exact probability ties count as "
                "half-correct. ECE uses 10 fixed-width probability bins."
            ),
            "",
            "Split-level metrics are in `split_metrics.csv`.",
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
    latent_dim: int = DEFAULT_LATENT_DIM,
    regularization_strength: float = DEFAULT_REGULARIZATION,
    max_iter: int = 1000,
    task_scope: str = "direct",
) -> dict:
    """Run all requested scenarios and write deterministic outputs."""
    if split_count <= 0:
        raise ValueError("split_count must be positive")
    if task_scope != "direct":
        raise ValueError("The primary ideal-point contract supports direct tasks only")
    unknown = [scenario for scenario in scenarios if scenario not in SCENARIOS]
    if unknown:
        raise ValueError(f"Unknown scenarios: {unknown}")
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    split_rows: list[dict] = []
    scenario_metadata: dict[str, dict] = {}
    for scenario in scenarios:
        data = load_scenario(comparisons_path, scenario, task_scope)
        participant_all, a_all, b_all, _ = data.profiles()
        category_profiles = pd.concat(
            [participant_all, a_all, b_all], ignore_index=True
        )
        for split in range(split_count):
            split_seed = seed + split
            train_mask, test_mask = respondent_split(
                data, test_fraction=test_fraction, seed=split_seed
            )
            participant_train, a_train, b_train, y_train = data.profiles(train_mask)
            predictor = IdealPointTrainer(
                attributes=data.attributes,
                latent_dim=latent_dim,
                regularization_strength=regularization_strength,
                max_iter=max_iter,
                random_state=split_seed,
            ).fit(
                participant_train,
                a_train,
                b_train,
                y_train,
                category_profiles=category_profiles,
            )
            participant_test, a_test, b_test, y_test = data.profiles(test_mask)
            train_scores = predictor.decision_function(
                participant_train, a_train, b_train
            )
            test_scores = predictor.decision_function(
                participant_test, a_test, b_test
            )
            train_metrics = _metrics(data, train_mask, train_scores, y_train)
            test_metrics = _metrics(data, test_mask, test_scores, y_test)
            split_rows.append(
                {
                    "model": "ideal_point",
                    "scenario": scenario,
                    "condition": data.condition,
                    "label": data.label,
                    "split": split,
                    "seed": split_seed,
                    "task_scope": task_scope,
                    "latent_dim": latent_dim,
                    "attributes": "|".join(data.attributes),
                    "attribute_count": len(data.attributes),
                    "encoded_profile_features": len(
                        predictor.encoded_feature_names
                    ),
                    "model_parameters": predictor.parameter_count,
                    "optimizer": "scipy_lbfgsb",
                    "optimizer_success": predictor.optimization_success,
                    "optimizer_status": predictor.optimization_status,
                    "optimizer_iterations": predictor.optimization_iterations,
                    "training_objective": predictor.training_objective,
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
                    "model_parameters": predictor.parameter_count,
                    "reference_categories": predictor.reference_categories,
                }

    split_metrics = pd.DataFrame(split_rows)
    summary = _summary(split_metrics)
    metadata = {
        "model": "attribute-informed ideal point",
        "formula": (
            "logit P(a chosen|z) = -||zA-x_aC||^2 + ||zA-x_bC||^2 "
            "+ gamma'(x_a-x_b)"
        ),
        "latent_dim": latent_dim,
        "dimension_selection": "fixed a priori; no test-set selection",
        "participant_representation": (
            "linear map of observed categorical profile; no respondent-ID embedding"
        ),
        "candidate_representation": "linear map of observed categorical profile",
        "candidate_main_utility": True,
        "regularization": "L2 on all fitted parameters",
        "regularization_strength": regularization_strength,
        "optimizer": "SciPy L-BFGS-B with analytic gradients",
        "torch_dependency": False,
        "encoder": "reference-category one-hot; shared across profile roles",
        "encoder_fit_scope": (
            "all scenario profile levels without outcomes; parameters use "
            "training comparisons only"
        ),
        "task_scope": task_scope,
        "split_unit": "respondent",
        "seed": seed,
        "splits": split_count,
        "test_fraction": test_fraction,
        "train_fraction": 1.0 - test_fraction,
        "tie_rule": "exact P(a)=0.5 predictions count as 0.5 correct",
        "calibration_metric": "ECE with 10 fixed-width bins",
        "comparisons_path": str(Path(comparisons_path).resolve()),
        "scenarios": scenario_metadata,
    }
    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    summary.to_csv(destination / "summary.csv", index=False)
    (destination / "metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    _write_results_markdown(summary, metadata, destination / "RESULTS.md")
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
    parser.add_argument("--output-dir", type=Path, default=HERE / "results")
    parser.add_argument(
        "--scenarios",
        nargs="+",
        choices=list(SCENARIOS),
        default=list(SCENARIOS),
    )
    parser.add_argument("--splits", type=int, default=DEFAULT_SPLITS)
    parser.add_argument("--test-fraction", type=float, default=DEFAULT_TEST_FRACTION)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--latent-dim", type=int, default=DEFAULT_LATENT_DIM)
    parser.add_argument(
        "--regularization-strength",
        type=float,
        default=DEFAULT_REGULARIZATION,
    )
    parser.add_argument("--max-iter", type=int, default=1000)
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
        latent_dim=arguments.latent_dim,
        regularization_strength=arguments.regularization_strength,
        max_iter=arguments.max_iter,
    )
    print(json.dumps(result, indent=2))
