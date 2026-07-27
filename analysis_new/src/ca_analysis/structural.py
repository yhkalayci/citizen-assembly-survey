"""Held-out structural metric models and political-alignment omission tests."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize

from .config import (
    CONDITIONS, DATA_DIR, DEMOGRAPHIC_ATTRIBUTES, FIGURES_DIR, ORDERS, TABLES_DIR,
    ensure_output_dirs,
)


SEED = 20260719
NONINFERIORITY_MARGIN = 0.02


@dataclass
class ChoiceData:
    respondent_ids: np.ndarray
    task_types: np.ndarray
    task_indices: np.ndarray
    y: np.ndarray
    distance1: np.ndarray
    distance2: np.ndarray
    features: list[str]


def _distance(attribute: str, left: pd.Series, right: pd.Series) -> np.ndarray:
    if attribute in ORDERS:
        mapping = {value: index for index, value in enumerate(ORDERS[attribute])}
        left_index = left.map(mapping).to_numpy(float)
        right_index = right.map(mapping).to_numpy(float)
        return np.abs(left_index - right_index) / max(len(mapping) - 1, 1)
    return (left.to_numpy(str) != right.to_numpy(str)).astype(float)


def build_choice_data(frame: pd.DataFrame, condition: str, features: list[str]) -> ChoiceData:
    subset = frame[frame["condition"] == condition].copy()
    needed = []
    for feature in features:
        needed.extend([
            f"respondent_{feature}", f"candidate1_{feature}", f"candidate2_{feature}",
        ])
    subset = subset[(subset[needed] != "").all(axis=1)].copy()
    distance1 = np.column_stack([
        _distance(feature, subset[f"respondent_{feature}"], subset[f"candidate1_{feature}"])
        for feature in features
    ])
    distance2 = np.column_stack([
        _distance(feature, subset[f"respondent_{feature}"], subset[f"candidate2_{feature}"])
        for feature in features
    ])
    return ChoiceData(
        respondent_ids=subset["respondent_id"].astype(str).to_numpy(),
        task_types=subset["task_type"].astype(str).to_numpy(),
        task_indices=subset["task_index"].astype(str).to_numpy(),
        y=np.where(subset["chosen_side"].to_numpy(int) == 1, 1.0, -1.0),
        distance1=distance1, distance2=distance2, features=features,
    )


def _logistic_loss_and_gradient(weights, phi, y, penalty):
    with np.errstate(all="ignore"):
        margins = y * (phi @ weights)
    loss = np.logaddexp(0, -margins).mean() + 0.5 * penalty * np.dot(weights, weights)
    coefficient = -y / (1 + np.exp(np.clip(margins, -40, 40)))
    with np.errstate(all="ignore"):
        gradient = phi.T @ coefficient / len(y) + penalty * weights
    return loss, gradient


def fit_weighted(data: ChoiceData, mask: np.ndarray, penalty: float = 0.01) -> np.ndarray:
    phi = data.distance2[mask] - data.distance1[mask]
    result = minimize(
        lambda value: _logistic_loss_and_gradient(value, phi, data.y[mask], penalty),
        np.ones(len(data.features)), method="L-BFGS-B", jac=True,
        bounds=[(0, None)] * len(data.features), options={"maxiter": 300},
    )
    if not result.success:
        raise RuntimeError(f"Weighted metric optimization failed: {result.message}")
    return result.x


def _lower_from_parameters(parameters: np.ndarray, dimension: int) -> np.ndarray:
    matrix = np.zeros((dimension, dimension))
    matrix[np.tril_indices(dimension)] = parameters
    return matrix


def fit_mahalanobis(
    data: ChoiceData, mask: np.ndarray, initial_weights: np.ndarray, penalty: float = 0.02,
) -> np.ndarray:
    """Fit PSD M=L.T@L on attribute-distance vectors with logistic ranking loss."""
    d1, d2, y = data.distance1[mask], data.distance2[mask], data.y[mask]
    dimension = len(data.features)
    lower_index = np.tril_indices(dimension)
    initial = np.zeros((dimension, dimension))
    initial[np.diag_indices(dimension)] = np.sqrt(np.maximum(initial_weights, 1e-4))

    def objective(parameters):
        lower = _lower_from_parameters(parameters, dimension)
        with np.errstate(all="ignore"):
            transformed1 = d1 @ lower.T
            transformed2 = d2 @ lower.T
        score = np.sum(transformed2 ** 2, axis=1) - np.sum(transformed1 ** 2, axis=1)
        margins = y * score
        loss = np.logaddexp(0, -margins).mean() + 0.5 * penalty * np.sum(lower ** 2)
        coefficient = -y / (1 + np.exp(np.clip(margins, -40, 40)))
        weighted_q = np.einsum("n,ni,nj->ij", coefficient, d2, d2)
        weighted_q -= np.einsum("n,ni,nj->ij", coefficient, d1, d1)
        gradient_matrix = 2 * lower @ weighted_q / len(y) + penalty * lower
        return loss, gradient_matrix[lower_index]

    result = minimize(
        objective, initial[lower_index], method="L-BFGS-B", jac=True,
        options={"maxiter": 180, "ftol": 1e-9},
    )
    if not result.success:
        raise RuntimeError(f"Mahalanobis optimization failed: {result.message}")
    lower = _lower_from_parameters(result.x, dimension)
    return lower.T @ lower


def scores(data: ChoiceData, model: str, parameters) -> np.ndarray:
    if model == "unweighted":
        return data.distance2.sum(axis=1) - data.distance1.sum(axis=1)
    if model == "weighted":
        with np.errstate(all="ignore"):
            return (data.distance2 - data.distance1) @ parameters
    if model == "mahalanobis":
        return np.einsum("ni,ij,nj->n", data.distance2, parameters, data.distance2) - np.einsum(
            "ni,ij,nj->n", data.distance1, parameters, data.distance1
        )
    raise ValueError(model)


def accuracy_details(data: ChoiceData, score: np.ndarray, mask: np.ndarray) -> tuple[float, float, int]:
    selected_score = score[mask]
    selected_y = data.y[mask]
    correct = np.where(selected_score == 0, 0.5, (selected_score * selected_y > 0).astype(float))
    row_accuracy = float(correct.mean())
    per_respondent = pd.DataFrame({
        "respondent_id": data.respondent_ids[mask], "correct": correct,
    }).groupby("respondent_id")["correct"].mean()
    return row_accuracy, float(per_respondent.mean()), int(len(per_respondent))


def respondent_splits(data: ChoiceData, split_count: int, test_fraction: float = 0.15):
    respondents = np.unique(data.respondent_ids)
    for split in range(split_count):
        rng = np.random.default_rng(SEED + split)
        shuffled = rng.permutation(respondents)
        test_n = max(1, round(test_fraction * len(shuffled)))
        test_ids = set(shuffled[:test_n])
        test_mask = np.array([value in test_ids for value in data.respondent_ids])
        yield split, ~test_mask, test_mask


def evaluate_condition(frame, condition: str, split_count: int) -> tuple[list[dict], list[dict]]:
    features = list(CONDITIONS[condition]["attributes"])
    data = build_choice_data(frame, condition, features)
    result_rows, parameter_rows = [], []
    for split, train_mask, test_mask in respondent_splits(data, split_count):
        weighted = fit_weighted(data, train_mask)
        mahalanobis = fit_mahalanobis(data, train_mask, weighted)
        models = {"unweighted": None, "weighted": weighted, "mahalanobis": mahalanobis}
        for model, parameters in models.items():
            score = scores(data, model, parameters)
            train_accuracy, train_respondent_accuracy, train_respondents = accuracy_details(
                data, score, train_mask
            )
            test_accuracy, test_respondent_accuracy, test_respondents = accuracy_details(
                data, score, test_mask
            )
            result_rows.append({
                "condition": condition, "split": split, "model": model,
                "train_accuracy": train_accuracy, "test_accuracy": test_accuracy,
                "train_respondent_accuracy": train_respondent_accuracy,
                "test_respondent_accuracy": test_respondent_accuracy,
                "train_respondents": train_respondents, "test_respondents": test_respondents,
                "features": "|".join(features),
            })
        for feature, weight in zip(features, weighted):
            parameter_rows.append({
                "condition": condition, "split": split, "model": "weighted",
                "parameter": feature, "value": weight,
            })
        for i, first in enumerate(features):
            for j, second in enumerate(features[i:], start=i):
                parameter_rows.append({
                    "condition": condition, "split": split, "model": "mahalanobis",
                    "parameter": f"{first}*{second}", "value": mahalanobis[i, j],
                })
    return result_rows, parameter_rows


def party_omission(frame, split_count: int) -> tuple[pd.DataFrame, dict]:
    condition = "climate_with_party"
    feature_sets = {
        "demographics_only": list(DEMOGRAPHIC_ATTRIBUTES),
        "demographics_plus_climate": list(DEMOGRAPHIC_ATTRIBUTES) + ["climate_concern"],
        "demographics_plus_party": list(DEMOGRAPHIC_ATTRIBUTES) + ["political_alignment"],
        "all_attributes": list(DEMOGRAPHIC_ATTRIBUTES) + ["climate_concern", "political_alignment"],
    }
    # Split membership is derived once from the all-feature complete-case data.
    base = build_choice_data(frame, condition, feature_sets["all_attributes"])
    split_membership = list(respondent_splits(base, split_count))
    rows = []
    for name, features in feature_sets.items():
        data = build_choice_data(frame, condition, features)
        if not np.array_equal(data.respondent_ids, base.respondent_ids):
            raise RuntimeError("Feature-set rows differ; paired omission comparison is invalid")
        for split, train_mask, test_mask in split_membership:
            weights = fit_weighted(data, train_mask)
            score = scores(data, "weighted", weights)
            test_accuracy, respondent_accuracy, respondents = accuracy_details(data, score, test_mask)
            rows.append({
                "feature_set": name, "split": split, "test_accuracy": test_accuracy,
                "test_respondent_accuracy": respondent_accuracy, "test_respondents": respondents,
                "features": "|".join(features),
            })
    results = pd.DataFrame(rows)
    pivot = results.pivot(index="split", columns="feature_set", values="test_respondent_accuracy")
    differences = pivot["demographics_plus_climate"] - pivot["all_attributes"]
    n = len(differences)
    mean = float(differences.mean())
    se = float(differences.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan
    lower_bound = mean - float(stats.t.ppf(0.95, n - 1)) * se if n > 1 else np.nan
    t_statistic = (mean + NONINFERIORITY_MARGIN) / se if se and se > 0 else np.nan
    p_value = float(1 - stats.t.cdf(t_statistic, n - 1)) if n > 1 and np.isfinite(t_statistic) else np.nan
    test = {
        "contrast": "demographics_plus_climate minus all_attributes",
        "unit": "split-level mean respondent accuracy",
        "splits": n, "mean_difference": mean, "standard_error": se,
        "noninferiority_margin": NONINFERIORITY_MARGIN,
        "one_sided_95_percent_lower_bound": lower_bound,
        "t_statistic_against_negative_margin": t_statistic,
        "one_sided_p_value": p_value,
        "noninferior": bool(lower_bound > -NONINFERIORITY_MARGIN),
    }
    return results, test


def summarize_results(results: pd.DataFrame) -> pd.DataFrame:
    return results.groupby(["condition", "model"]).agg(
        mean_test_accuracy=("test_accuracy", "mean"),
        sd_test_accuracy=("test_accuracy", "std"),
        mean_respondent_accuracy=("test_respondent_accuracy", "mean"),
        sd_respondent_accuracy=("test_respondent_accuracy", "std"),
        splits=("split", "count"),
    ).reset_index()


def paired_mahalanobis_tests(results: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for condition in CONDITIONS:
        subset = results[results["condition"] == condition].pivot(
            index="split", columns="model", values="test_respondent_accuracy"
        )
        difference = subset["mahalanobis"] - subset["weighted"]
        test = stats.ttest_rel(subset["mahalanobis"], subset["weighted"])
        rows.append({
            "condition": condition, "contrast": "mahalanobis_minus_weighted",
            "mean_difference": difference.mean(), "sd_difference": difference.std(ddof=1),
            "paired_t_statistic": test.statistic, "two_sided_p_value": test.pvalue,
            "splits": len(difference),
        })
    return pd.DataFrame(rows)


def plot_results(summary: pd.DataFrame) -> None:
    models = ["unweighted", "weighted"]
    model_labels = {
        "unweighted": "equal matching",
        "weighted": "learned weighted metric",
    }
    conditions = list(CONDITIONS)
    x = np.arange(len(conditions))
    width = 0.32
    fig, ax = plt.subplots(figsize=(10, 5.5))
    for index, model in enumerate(models):
        part = summary.set_index(["condition", "model"]).loc[
            [(condition, model) for condition in conditions]
        ]
        ax.bar(
            x + (index - 0.5) * width, part["mean_respondent_accuracy"], width,
            yerr=1.96 * part["sd_respondent_accuracy"] / np.sqrt(part["splits"]),
            capsize=3, label=model_labels[model],
        )
    ax.axhline(0.5, color="#666666", linestyle="--", linewidth=1)
    ax.set_xticks(x, [CONDITIONS[value]["label"] for value in conditions])
    ax.set_ylabel("Held-out respondent-level accuracy")
    ax.set_ylim(0.45, 0.82)
    ax.set_title("Held-out accuracy of representation models", fontweight="bold")
    ax.legend()
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "structural_model_accuracy.png", dpi=200)
    plt.close(fig)


def run(split_count: int = 20) -> dict:
    ensure_output_dirs()
    frame = pd.read_csv(DATA_DIR / "comparisons.csv", keep_default_na=False)
    rows, parameters = [], []
    for condition in CONDITIONS:
        condition_rows, condition_parameters = evaluate_condition(frame, condition, split_count)
        rows.extend(condition_rows)
        parameters.extend(condition_parameters)
    results = pd.DataFrame(rows)
    parameter_frame = pd.DataFrame(parameters)
    summary = summarize_results(results)
    paired = paired_mahalanobis_tests(results)
    omission, noninferiority = party_omission(frame, split_count)
    results.to_csv(TABLES_DIR / "structural_split_results.csv", index=False)
    parameter_frame.to_csv(TABLES_DIR / "structural_parameters.csv", index=False)
    summary.to_csv(TABLES_DIR / "structural_summary.csv", index=False)
    paired.to_csv(TABLES_DIR / "structural_mahalanobis_vs_weighted.csv", index=False)
    omission.to_csv(TABLES_DIR / "political_alignment_feature_sets.csv", index=False)
    omission.groupby("feature_set").agg(
        mean_test_accuracy=("test_accuracy", "mean"),
        mean_respondent_accuracy=("test_respondent_accuracy", "mean"),
        sd_respondent_accuracy=("test_respondent_accuracy", "std"),
        splits=("split", "count"),
    ).reset_index().to_csv(TABLES_DIR / "political_alignment_feature_set_summary.csv", index=False)
    (TABLES_DIR / "political_alignment_noninferiority.json").write_text(
        json.dumps(noninferiority, indent=2) + "\n"
    )
    plot_results(summary)
    metadata = {
        "seed": SEED, "splits": split_count, "test_fraction": 0.15,
        "split_unit": "respondent", "noninferiority": noninferiority,
        "consistency_analysis": "TODO: no repeated identical choice sets are available.",
    }
    (TABLES_DIR / "structural_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    return metadata
