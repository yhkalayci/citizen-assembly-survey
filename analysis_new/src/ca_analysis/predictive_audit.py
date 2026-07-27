"""Direct-choice predictive audit and a value-specific additive comparator.

The main evaluation trains and tests only on randomized direct pairwise choices
with respondent-level splits. Supplemental modes quantify how conclusions change
when ranking-derived comparisons are used for training or evaluation.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize
from scipy.special import expit

from .config import CONDITIONS, DATA_DIR, FIGURES_DIR, ORDERS, TABLES_DIR, ensure_output_dirs
from .structural import (
    ChoiceData, _distance, _logistic_loss_and_gradient, build_choice_data,
    fit_weighted, respondent_splits, scores,
)


SEED = 20260719
TEST_FRACTION = 0.15
PENALTY = 0.01


@dataclass
class FlexibleData:
    respondent_ids: np.ndarray
    task_types: np.ndarray
    task_indices: np.ndarray
    y: np.ndarray
    design: np.ndarray
    columns: list[str]


def _complete_subset(frame: pd.DataFrame, condition: str, features: list[str]) -> pd.DataFrame:
    subset = frame[frame["condition"] == condition].copy()
    needed: list[str] = []
    for feature in features:
        needed.extend([
            f"respondent_{feature}", f"candidate1_{feature}", f"candidate2_{feature}",
        ])
    return subset[(subset[needed] != "").all(axis=1)].copy()


def build_value_specific_data(
    frame: pd.DataFrame, condition: str, features: list[str], reference: ChoiceData,
) -> FlexibleData:
    """Create candidate-cost differences with value-specific categorical terms."""
    subset = _complete_subset(frame, condition, features)
    if not np.array_equal(subset["respondent_id"].astype(str).to_numpy(), reference.respondent_ids):
        raise RuntimeError("Value-specific and distance-model rows do not align")
    columns: list[str] = []
    blocks1: list[np.ndarray] = []
    blocks2: list[np.ndarray] = []
    for attribute in features:
        respondent = subset[f"respondent_{attribute}"].astype(str)
        candidate1 = subset[f"candidate1_{attribute}"].astype(str)
        candidate2 = subset[f"candidate2_{attribute}"].astype(str)
        if attribute in ORDERS:
            blocks1.append(_distance(attribute, respondent, candidate1)[:, None])
            blocks2.append(_distance(attribute, respondent, candidate2)[:, None])
            columns.append(f"ordinal_distance::{attribute}")
            continue
        respondent_values = sorted(respondent.unique())
        candidate_values = sorted(set(candidate1.unique()) | set(candidate2.unique()))
        for respondent_value in respondent_values:
            respondent_mask = respondent.to_numpy() == respondent_value
            for candidate_value in candidate_values:
                blocks1.append((respondent_mask & (candidate1.to_numpy() == candidate_value)).astype(float)[:, None])
                blocks2.append((respondent_mask & (candidate2.to_numpy() == candidate_value)).astype(float)[:, None])
                columns.append(f"{attribute}::{respondent_value}=>{candidate_value}")
    cost1 = np.column_stack(blocks1)
    cost2 = np.column_stack(blocks2)
    return FlexibleData(
        respondent_ids=reference.respondent_ids,
        task_types=reference.task_types,
        task_indices=reference.task_indices,
        y=reference.y,
        design=cost2 - cost1,
        columns=columns,
    )


def fit_equal_scale(data: ChoiceData, mask: np.ndarray) -> float:
    phi = (data.distance2.sum(axis=1) - data.distance1.sum(axis=1))[:, None]
    result = minimize(
        lambda value: _logistic_loss_and_gradient(value, phi[mask], data.y[mask], PENALTY),
        np.ones(1), method="L-BFGS-B", jac=True, bounds=[(0, None)],
    )
    if not result.success:
        raise RuntimeError(f"Equal-distance calibration failed: {result.message}")
    return float(result.x[0])


def fit_value_specific(data: FlexibleData, mask: np.ndarray) -> np.ndarray:
    result = minimize(
        lambda value: _logistic_loss_and_gradient(value, data.design[mask], data.y[mask], PENALTY),
        np.zeros(data.design.shape[1]), method="L-BFGS-B", jac=True,
        options={"maxiter": 400, "ftol": 1e-9},
    )
    if not result.success:
        raise RuntimeError(f"Value-specific optimization failed: {result.message}")
    return result.x


def _metrics(data: ChoiceData, score: np.ndarray, mask: np.ndarray) -> dict[str, float | int]:
    y = data.y[mask]
    selected_score = score[mask]
    correct = np.where(selected_score == 0, 0.5, (selected_score * y > 0).astype(float))
    per_respondent = pd.DataFrame({
        "respondent_id": data.respondent_ids[mask], "correct": correct,
    }).groupby("respondent_id")["correct"].mean()
    probability1 = expit(selected_score)
    observed1 = (y == 1).astype(float)
    return {
        "accuracy": float(correct.mean()),
        "respondent_accuracy": float(per_respondent.mean()),
        "log_loss": float(np.logaddexp(0, -y * selected_score).mean()),
        "brier_score": float(np.mean((probability1 - observed1) ** 2)),
        "test_rows": int(mask.sum()),
        "test_respondents": int(len(per_respondent)),
    }


def _profile_arrays(frame: pd.DataFrame, condition: str, features: list[str]) -> dict[str, np.ndarray]:
    subset = _complete_subset(frame, condition, features)
    return {
        "gender": subset["respondent_gender"].astype(str).to_numpy(),
        "age_group": subset["respondent_age_group"].astype(str).to_numpy(),
    }


def _cue_relation(data: ChoiceData, condition: str) -> np.ndarray:
    relation = np.full(len(data.y), "not_applicable", dtype=object)
    if condition != "climate_with_party":
        return relation
    party = data.features.index("political_alignment")
    concern = data.features.index("climate_concern")
    party_delta = data.distance2[:, party] - data.distance1[:, party]
    concern_delta = data.distance2[:, concern] - data.distance1[:, concern]
    product = party_delta * concern_delta
    relation[product > 0] = "agree"
    relation[product < 0] = "conflict"
    relation[product == 0] = "one_or_both_tied"
    return relation


def _prediction_rows(
    data: ChoiceData, condition: str, split: int, model: str, score: np.ndarray,
    mask: np.ndarray, profiles: dict[str, np.ndarray], cue_relation: np.ndarray,
) -> list[dict]:
    indices = np.flatnonzero(mask)
    rows: list[dict] = []
    for index in indices:
        probability1 = float(expit(score[index]))
        observed1 = float(data.y[index] == 1)
        prediction1 = probability1 > 0.5
        correct = 0.5 if probability1 == 0.5 else float(prediction1 == bool(observed1))
        rows.append({
            "condition": condition, "split": split, "model": model,
            "respondent_id": data.respondent_ids[index],
            "task_type": data.task_types[index], "task_index": data.task_indices[index],
            "observed_candidate1": observed1, "probability_candidate1": probability1,
            "confidence_margin": 2 * abs(probability1 - 0.5), "correct": correct,
            "gender": profiles["gender"][index], "age_group": profiles["age_group"][index],
            "party_concern_relation": cue_relation[index],
        })
    return rows


def corrected_contrasts(results: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    comparisons = [
        ("weighted_distance", "equal_matching"),
        ("value_specific_additive", "weighted_distance"),
    ]
    for condition in CONDITIONS:
        pivot = results[results["condition"] == condition].pivot(
            index="split", columns="model", values="respondent_accuracy"
        )
        for first, second in comparisons:
            difference = pivot[first] - pivot[second]
            n = len(difference)
            variance = float(difference.var(ddof=1))
            corrected_se = np.sqrt((1 / n + TEST_FRACTION / (1 - TEST_FRACTION)) * variance)
            critical = float(stats.t.ppf(0.975, n - 1))
            statistic = float(difference.mean() / corrected_se) if corrected_se > 0 else np.nan
            rows.append({
                "condition": condition, "contrast": f"{first}_minus_{second}",
                "mean_difference": float(difference.mean()),
                "corrected_standard_error": corrected_se,
                "ci_low": float(difference.mean() - critical * corrected_se),
                "ci_high": float(difference.mean() + critical * corrected_se),
                "t_statistic": statistic,
                "two_sided_p_value": float(2 * stats.t.sf(abs(statistic), n - 1)),
                "splits": n, "correction": "Nadeau-Bengio repeated-holdout",
            })
    return pd.DataFrame(rows)


def diagnostic_tables(predictions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    calibration = predictions.copy()
    calibration["probability_bin"] = pd.cut(
        calibration["probability_candidate1"], np.linspace(0, 1, 11),
        include_lowest=True, duplicates="drop",
    )
    calibration = calibration.groupby(
        ["condition", "model", "probability_bin"], observed=True
    ).agg(
        mean_predicted=("probability_candidate1", "mean"),
        observed_share=("observed_candidate1", "mean"), rows=("correct", "size"),
    ).reset_index()

    margin = predictions.copy()
    margin["margin_bin"] = pd.cut(
        margin["confidence_margin"], [0, 0.1, 0.3, 0.6, 1.000001],
        labels=["0-.1", ".1-.3", ".3-.6", ".6-1"], include_lowest=True,
    )
    margin = margin.groupby(
        ["condition", "model", "margin_bin"], observed=True
    ).agg(accuracy=("correct", "mean"), rows=("correct", "size")).reset_index()

    subgroup_parts: list[pd.DataFrame] = []
    for attribute in ["gender", "age_group"]:
        part = predictions.groupby(
            ["condition", "model", attribute]
        ).agg(
            accuracy=("correct", "mean"),
            respondents=("respondent_id", "nunique"), rows=("correct", "size"),
        ).reset_index().rename(columns={attribute: "subgroup_value"})
        part["subgroup_attribute"] = attribute
        subgroup_parts.append(part[part["respondents"] >= 30])
    subgroups = pd.concat(subgroup_parts, ignore_index=True)

    relation = predictions[
        predictions["party_concern_relation"] != "not_applicable"
    ].groupby(["model", "party_concern_relation"]).agg(
        accuracy=("correct", "mean"), respondents=("respondent_id", "nunique"),
        rows=("correct", "size"),
    ).reset_index()
    return calibration, margin, subgroups, relation


def robustness_modes(frame: pd.DataFrame, split_count: int) -> pd.DataFrame:
    rows: list[dict] = []
    for condition in CONDITIONS:
        features = list(CONDITIONS[condition]["attributes"])
        data = build_choice_data(frame, condition, features)
        pairwise = data.task_types == "pairwise"
        ranking = data.task_types == "ranking"
        modes = {
            "direct_only": (pairwise, pairwise),
            "all_train_direct_test": (np.ones(len(data.y), dtype=bool), pairwise),
            "all_comparisons": (np.ones(len(data.y), dtype=bool), np.ones(len(data.y), dtype=bool)),
        }
        if ranking.any():
            modes["ranking_only"] = (ranking, ranking)
        for split, train_respondents, test_respondents in respondent_splits(
            data, split_count, TEST_FRACTION
        ):
            for mode, (train_tasks, test_tasks) in modes.items():
                train_mask = train_respondents & train_tasks
                test_mask = test_respondents & test_tasks
                equal_scale = fit_equal_scale(data, train_mask)
                weighted = fit_weighted(data, train_mask, PENALTY)
                model_scores = {
                    "equal_matching": equal_scale * scores(data, "unweighted", None),
                    "weighted_distance": scores(data, "weighted", weighted),
                }
                for model, score in model_scores.items():
                    rows.append({
                        "condition": condition, "split": split, "mode": mode, "model": model,
                        **_metrics(data, score, test_mask),
                    })
    return pd.DataFrame(rows)


def plot_accuracy(summary: pd.DataFrame) -> None:
    models = ["equal_matching", "weighted_distance", "value_specific_additive"]
    labels = ["Equal matching", "Weighted distance", "Value-specific additive"]
    x = np.arange(len(CONDITIONS))
    width = 0.24
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    indexed = summary.set_index(["condition", "model"])
    for position, (model, label) in enumerate(zip(models, labels)):
        values = [indexed.loc[(condition, model), "mean_respondent_accuracy"] for condition in CONDITIONS]
        ax.bar(x + (position - 1) * width, values, width, label=label)
    ax.axhline(0.5, color="#666666", linestyle="--", linewidth=1)
    ax.set_xticks(x, [CONDITIONS[value]["label"] for value in CONDITIONS])
    ax.set_ylabel("Held-out direct-choice accuracy")
    ax.set_ylim(0.48, 0.80)
    ax.set_title("Direct-choice predictive audit", fontweight="bold")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "direct_choice_model_accuracy.png", dpi=200)
    plt.close(fig)


def plot_calibration(calibration: pd.DataFrame) -> None:
    models = ["equal_matching", "weighted_distance", "value_specific_additive"]
    labels = ["Equal", "Weighted", "Value-specific"]
    fig, axes = plt.subplots(1, len(CONDITIONS), figsize=(14, 4.4), sharex=True, sharey=True)
    for ax, condition in zip(axes, CONDITIONS):
        ax.plot([0, 1], [0, 1], linestyle="--", color="#777777", linewidth=1)
        for model, label in zip(models, labels):
            part = calibration[
                (calibration["condition"] == condition) & (calibration["model"] == model)
            ]
            ax.plot(part["mean_predicted"], part["observed_share"], marker="o", label=label)
        ax.set_title(CONDITIONS[condition]["label"])
        ax.set_xlabel("Predicted P(candidate 1)")
        ax.grid(alpha=0.2)
    axes[0].set_ylabel("Observed candidate-1 share")
    axes[-1].legend(frameon=False, fontsize=8)
    fig.suptitle("Calibration on held-out direct choices", fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "direct_choice_calibration.png", dpi=200)
    plt.close(fig)


def run(split_count: int = 20) -> dict:
    ensure_output_dirs()
    frame = pd.read_csv(DATA_DIR / "comparisons.csv", keep_default_na=False)
    result_rows: list[dict] = []
    prediction_rows: list[dict] = []
    parameter_rows: list[dict] = []
    for condition in CONDITIONS:
        features = list(CONDITIONS[condition]["attributes"])
        data = build_choice_data(frame, condition, features)
        flexible = build_value_specific_data(frame, condition, features, data)
        profiles = _profile_arrays(frame, condition, features)
        relation = _cue_relation(data, condition)
        direct = data.task_types == "pairwise"
        for split, train_respondents, test_respondents in respondent_splits(
            data, split_count, TEST_FRACTION
        ):
            train_mask = train_respondents & direct
            test_mask = test_respondents & direct
            equal_scale = fit_equal_scale(data, train_mask)
            weighted = fit_weighted(data, train_mask, PENALTY)
            value_specific = fit_value_specific(flexible, train_mask)
            # Some Accelerate/NumPy builds leave floating-point status flags set
            # after L-BFGS even when the returned arrays are finite.
            with np.errstate(all="ignore"):
                value_specific_score = flexible.design @ value_specific
            if not np.isfinite(value_specific_score).all():
                raise FloatingPointError("Non-finite value-specific predictions")
            model_scores = {
                "equal_matching": equal_scale * scores(data, "unweighted", None),
                "weighted_distance": scores(data, "weighted", weighted),
                "value_specific_additive": value_specific_score,
            }
            for model, score in model_scores.items():
                result_rows.append({
                    "condition": condition, "split": split, "model": model,
                    **_metrics(data, score, test_mask),
                })
                prediction_rows.extend(_prediction_rows(
                    data, condition, split, model, score, test_mask, profiles, relation
                ))
            for feature, value in zip(features, weighted):
                parameter_rows.append({
                    "condition": condition, "split": split, "model": "weighted_distance",
                    "parameter": feature, "value": value,
                })
    results = pd.DataFrame(result_rows)
    predictions = pd.DataFrame(prediction_rows)
    parameters = pd.DataFrame(parameter_rows)
    summary = results.groupby(["condition", "model"]).agg(
        mean_accuracy=("accuracy", "mean"), sd_accuracy=("accuracy", "std"),
        mean_respondent_accuracy=("respondent_accuracy", "mean"),
        sd_respondent_accuracy=("respondent_accuracy", "std"),
        mean_log_loss=("log_loss", "mean"), mean_brier_score=("brier_score", "mean"),
        splits=("split", "count"),
    ).reset_index()
    contrasts = corrected_contrasts(results)
    calibration, margin, subgroups, relation = diagnostic_tables(predictions)
    robustness = robustness_modes(frame, split_count)
    robustness_summary = robustness.groupby(["condition", "mode", "model"]).agg(
        mean_respondent_accuracy=("respondent_accuracy", "mean"),
        mean_log_loss=("log_loss", "mean"), mean_brier_score=("brier_score", "mean"),
        splits=("split", "count"),
    ).reset_index()

    outputs = {
        "direct_choice_split_results.csv": results,
        "direct_choice_summary.csv": summary,
        "direct_choice_corrected_contrasts.csv": contrasts,
        "direct_choice_predictions.csv": predictions,
        "direct_choice_weight_parameters.csv": parameters,
        "direct_choice_calibration.csv": calibration,
        "direct_choice_margin_accuracy.csv": margin,
        "direct_choice_subgroup_accuracy.csv": subgroups,
        "direct_choice_party_concern_agreement.csv": relation,
        "comparison_source_robustness.csv": robustness,
        "comparison_source_robustness_summary.csv": robustness_summary,
    }
    for filename, output in outputs.items():
        output.to_csv(TABLES_DIR / filename, index=False)
    plot_accuracy(summary)
    plot_calibration(calibration)
    metadata = {
        "seed": SEED, "splits": split_count, "test_fraction": TEST_FRACTION,
        "split_unit": "respondent", "main_training_rows": "direct pairwise only",
        "main_evaluation_rows": "direct pairwise only", "penalty": PENALTY,
        "absolute_accuracy_intervals": (
            "Not reported: split repetitions overlap. Corrected intervals are reported for paired differences."
        ),
    }
    (TABLES_DIR / "direct_choice_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    return metadata
