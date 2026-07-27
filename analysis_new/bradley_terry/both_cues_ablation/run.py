"""Ablate party and climate concern in the both-cues survey.

The experiment fits weighted L1 and same-attribute conditional
Bradley--Terry models using four nested feature sets:

1. demographics only;
2. demographics plus party;
3. demographics plus climate concern;
4. demographics plus both cues.

All specifications use the same respondent-held-out splits and test rows.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.special import expit


HERE = Path(__file__).resolve().parent
BRADLEY_TERRY_DIR = HERE.parent
ANALYSIS_DIR = BRADLEY_TERRY_DIR.parent
ROOT = ANALYSIS_DIR.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.data import load_scenario, respondent_split  # noqa: E402
from bradley_terry.large_margin_l1.model import (  # noqa: E402
    build_l1_design,
    fit_large_margin_l1,
)
from bradley_terry.model import (  # noqa: E402
    ConditionalBradleyTerryTrainer,
    symmetric_accuracy,
)
from bradley_terry.run import _metrics  # noqa: E402
from ca_analysis.config import DEMOGRAPHIC_ATTRIBUTES  # noqa: E402


DEFAULT_SEED = 20260719
DEFAULT_BOOTSTRAP_SEED = 20260725
DEFAULT_TEST_FRACTION = 0.15
DEFAULT_SPLITS = 20
DEFAULT_BOOTSTRAP_SAMPLES = 20_000
DEFAULT_L1_REGULARIZATION = 0.01
DEFAULT_L1_MARGIN = 1.0
DEFAULT_BT_C = 1.0

PARTY = "political_alignment"
CONCERN = "climate_concern"
FEATURE_SETS = {
    "demographics": tuple(DEMOGRAPHIC_ATTRIBUTES),
    "demographics_party": (*DEMOGRAPHIC_ATTRIBUTES, PARTY),
    "demographics_concern": (*DEMOGRAPHIC_ATTRIBUTES, CONCERN),
    "demographics_both": (*DEMOGRAPHIC_ATTRIBUTES, PARTY, CONCERN),
}
FEATURE_LABELS = {
    "demographics": "Demographics",
    "demographics_party": "Demographics + party",
    "demographics_concern": "Demographics + concern",
    "demographics_both": "Demographics + both",
}
MODEL_ORDER = ("weighted_l1", "conditional_bt")
MODEL_LABELS = {
    "weighted_l1": "Weighted L1",
    "conditional_bt": "Conditional BT",
}
CONTRASTS = {
    "party_vs_demographics": (
        "demographics_party",
        "demographics",
        "Party added to demographics",
    ),
    "concern_vs_demographics": (
        "demographics_concern",
        "demographics",
        "Concern added to demographics",
    ),
    "both_vs_party": (
        "demographics_both",
        "demographics_party",
        "Concern added given party",
    ),
    "both_vs_concern": (
        "demographics_both",
        "demographics_concern",
        "Party added given concern",
    ),
    "both_vs_demographics": (
        "demographics_both",
        "demographics",
        "Both cues added to demographics",
    ),
}


def _profile_subset(
    frame: pd.DataFrame,
    attributes: Sequence[str],
) -> pd.DataFrame:
    """Return a reset profile frame in the requested attribute order."""
    return frame.loc[:, list(attributes)].reset_index(drop=True)


def _prediction_rows(
    *,
    model: str,
    feature_set: str,
    split: int,
    seed: int,
    comparison_indices: np.ndarray,
    respondent_ids: np.ndarray,
    outcomes: np.ndarray,
    scores: np.ndarray,
) -> list[dict]:
    """Return test-row diagnostics used for paired comparisons."""
    y = np.asarray(outcomes, dtype=int)
    values = np.asarray(scores, dtype=float)
    accuracy, correctness = symmetric_accuracy(y, values)
    if not np.isfinite(accuracy):
        raise RuntimeError("Non-finite test accuracy")
    probabilities = expit(values)
    signed = 2 * y - 1
    losses = np.logaddexp(0.0, -signed * values)
    brier = (probabilities - y) ** 2
    return [
        {
            "model": model,
            "feature_set": feature_set,
            "split": split,
            "seed": seed,
            "comparison_index": int(comparison_index),
            "respondent_id": str(respondent_id),
            "outcome": int(outcome),
            "score": float(score),
            "probability_candidate1": float(probability),
            "correctness": float(correct),
            "log_loss": float(loss),
            "brier_score": float(brier_value),
        }
        for (
            comparison_index,
            respondent_id,
            outcome,
            score,
            probability,
            correct,
            loss,
            brier_value,
        ) in zip(
            comparison_indices,
            respondent_ids,
            y,
            values,
            probabilities,
            correctness,
            losses,
            brier,
        )
    ]


def _summarize(split_metrics: pd.DataFrame) -> pd.DataFrame:
    """Summarize each model and feature set over shared splits."""
    summary = (
        split_metrics.groupby(
            ["model", "feature_set"],
            as_index=False,
            sort=False,
        )
        .agg(
            attributes=("attributes", "first"),
            attribute_count=("attribute_count", "first"),
            model_parameters=("model_parameters", "first"),
            splits=("split", "size"),
            respondents=("total_respondents", "first"),
            comparisons=("total_rows", "first"),
            mean_train_accuracy=("train_accuracy", "mean"),
            sd_train_accuracy=("train_accuracy", "std"),
            mean_test_accuracy=("test_accuracy", "mean"),
            sd_test_accuracy=("test_accuracy", "std"),
            mean_generalization_gap=(
                "generalization_gap",
                "mean",
            ),
            mean_train_log_loss=("train_log_loss", "mean"),
            sd_train_log_loss=("train_log_loss", "std"),
            mean_test_log_loss=("test_log_loss", "mean"),
            sd_test_log_loss=("test_log_loss", "std"),
            mean_test_brier_score=("test_brier_score", "mean"),
            sd_test_brier_score=("test_brier_score", "std"),
        )
    )
    summary["model"] = pd.Categorical(
        summary["model"], categories=MODEL_ORDER, ordered=True
    )
    summary["feature_set"] = pd.Categorical(
        summary["feature_set"],
        categories=tuple(FEATURE_SETS),
        ordered=True,
    )
    summary = summary.sort_values(["model", "feature_set"]).reset_index(
        drop=True
    )
    summary["model"] = summary["model"].astype(str)
    summary["feature_set"] = summary["feature_set"].astype(str)
    return summary


def _split_contrasts(split_metrics: pd.DataFrame) -> pd.DataFrame:
    """Compute enhanced-minus-baseline metrics within every shared split."""
    indexed = split_metrics.set_index(["model", "feature_set", "split"])
    rows: list[dict] = []
    for model in MODEL_ORDER:
        for contrast, (
            enhanced,
            baseline,
            label,
        ) in CONTRASTS.items():
            for split in sorted(split_metrics["split"].unique()):
                enhanced_row = indexed.loc[(model, enhanced, split)]
                baseline_row = indexed.loc[(model, baseline, split)]
                if enhanced_row["seed"] != baseline_row["seed"]:
                    raise RuntimeError("Paired specifications use different seeds")
                if (
                    enhanced_row["test_rows"] != baseline_row["test_rows"]
                    or enhanced_row["test_respondents"]
                    != baseline_row["test_respondents"]
                ):
                    raise RuntimeError(
                        "Paired specifications do not share test observations"
                    )
                rows.append(
                    {
                        "model": model,
                        "contrast": contrast,
                        "contrast_label": label,
                        "enhanced_feature_set": enhanced,
                        "baseline_feature_set": baseline,
                        "split": int(split),
                        "seed": int(enhanced_row["seed"]),
                        "accuracy_gain": float(
                            enhanced_row["test_accuracy"]
                            - baseline_row["test_accuracy"]
                        ),
                        "log_loss_reduction": float(
                            baseline_row["test_log_loss"]
                            - enhanced_row["test_log_loss"]
                        ),
                        "brier_reduction": float(
                            baseline_row["test_brier_score"]
                            - enhanced_row["test_brier_score"]
                        ),
                    }
                )
    return pd.DataFrame(rows)


def _participant_contrasts(predictions: pd.DataFrame) -> pd.DataFrame:
    """Average paired test-prediction gains within each respondent."""
    keys = ["split", "seed", "comparison_index", "respondent_id", "outcome"]
    rows: list[pd.DataFrame] = []
    for model in MODEL_ORDER:
        model_rows = predictions[predictions["model"] == model]
        for contrast, (
            enhanced,
            baseline,
            label,
        ) in CONTRASTS.items():
            enhanced_rows = model_rows[
                model_rows["feature_set"] == enhanced
            ].set_index(keys)
            baseline_rows = model_rows[
                model_rows["feature_set"] == baseline
            ].set_index(keys)
            if not enhanced_rows.index.equals(baseline_rows.index):
                raise RuntimeError(
                    f"Prediction rows do not align for {model}/{contrast}"
                )
            paired = pd.DataFrame(
                {
                    "accuracy_gain": (
                        enhanced_rows["correctness"]
                        - baseline_rows["correctness"]
                    ),
                    "log_loss_reduction": (
                        baseline_rows["log_loss"]
                        - enhanced_rows["log_loss"]
                    ),
                    "brier_reduction": (
                        baseline_rows["brier_score"]
                        - enhanced_rows["brier_score"]
                    ),
                }
            ).reset_index()
            participant = (
                paired.groupby("respondent_id", as_index=False)
                .agg(
                    test_prediction_rows=("accuracy_gain", "size"),
                    accuracy_gain=("accuracy_gain", "mean"),
                    log_loss_reduction=("log_loss_reduction", "mean"),
                    brier_reduction=("brier_reduction", "mean"),
                )
            )
            participant.insert(0, "contrast_label", label)
            participant.insert(0, "contrast", contrast)
            participant.insert(0, "model", model)
            rows.append(participant)
    return pd.concat(rows, ignore_index=True)


def _bootstrap_mean_ci(
    values: np.ndarray,
    *,
    samples: int,
    rng: np.random.Generator,
) -> tuple[float, float, float, float]:
    """Return mean, percentile CI, and a two-sided bootstrap tail diagnostic."""
    observed = np.asarray(values, dtype=float)
    if observed.ndim != 1 or len(observed) < 2:
        raise ValueError("Bootstrap input must contain at least two values")
    if not np.isfinite(observed).all() or samples < 100:
        raise ValueError("Bootstrap values and sample count must be valid")
    draws = np.empty(samples, dtype=float)
    chunk_size = min(2_000, samples)
    for start in range(0, samples, chunk_size):
        stop = min(start + chunk_size, samples)
        indices = rng.integers(
            0,
            len(observed),
            size=(stop - start, len(observed)),
        )
        draws[start:stop] = observed[indices].mean(axis=1)
    lower, upper = np.quantile(draws, [0.025, 0.975])
    tail = min(
        float(np.mean(draws <= 0.0)),
        float(np.mean(draws >= 0.0)),
    )
    return (
        float(observed.mean()),
        float(lower),
        float(upper),
        min(1.0, 2.0 * tail),
    )


def _contrast_summary(
    split_contrasts: pd.DataFrame,
    participant_contrasts: pd.DataFrame,
    *,
    bootstrap_samples: int,
    bootstrap_seed: int,
) -> pd.DataFrame:
    """Combine descriptive split variation with participant-clustered CIs."""
    rng = np.random.default_rng(bootstrap_seed)
    rows: list[dict] = []
    for model in MODEL_ORDER:
        for contrast, (
            enhanced,
            baseline,
            label,
        ) in CONTRASTS.items():
            split_part = split_contrasts[
                (split_contrasts["model"] == model)
                & (split_contrasts["contrast"] == contrast)
            ]
            participant_part = participant_contrasts[
                (participant_contrasts["model"] == model)
                & (participant_contrasts["contrast"] == contrast)
            ]
            (
                participant_accuracy_gain,
                accuracy_ci_low,
                accuracy_ci_high,
                accuracy_bootstrap_p,
            ) = _bootstrap_mean_ci(
                participant_part["accuracy_gain"].to_numpy(),
                samples=bootstrap_samples,
                rng=rng,
            )
            (
                participant_log_loss_reduction,
                log_loss_ci_low,
                log_loss_ci_high,
                log_loss_bootstrap_p,
            ) = _bootstrap_mean_ci(
                participant_part["log_loss_reduction"].to_numpy(),
                samples=bootstrap_samples,
                rng=rng,
            )
            rows.append(
                {
                    "model": model,
                    "contrast": contrast,
                    "contrast_label": label,
                    "enhanced_feature_set": enhanced,
                    "baseline_feature_set": baseline,
                    "splits": len(split_part),
                    "mean_split_accuracy_gain": float(
                        split_part["accuracy_gain"].mean()
                    ),
                    "sd_split_accuracy_gain": float(
                        split_part["accuracy_gain"].std(ddof=1)
                    ),
                    "positive_accuracy_splits": int(
                        (split_part["accuracy_gain"] > 0).sum()
                    ),
                    "mean_split_log_loss_reduction": float(
                        split_part["log_loss_reduction"].mean()
                    ),
                    "sd_split_log_loss_reduction": float(
                        split_part["log_loss_reduction"].std(ddof=1)
                    ),
                    "positive_log_loss_splits": int(
                        (split_part["log_loss_reduction"] > 0).sum()
                    ),
                    "participants_with_test_predictions": len(
                        participant_part
                    ),
                    "participant_mean_accuracy_gain": (
                        participant_accuracy_gain
                    ),
                    "participant_accuracy_gain_ci_low": accuracy_ci_low,
                    "participant_accuracy_gain_ci_high": accuracy_ci_high,
                    "participant_accuracy_gain_bootstrap_p": (
                        accuracy_bootstrap_p
                    ),
                    "participant_mean_log_loss_reduction": (
                        participant_log_loss_reduction
                    ),
                    "participant_log_loss_reduction_ci_low": (
                        log_loss_ci_low
                    ),
                    "participant_log_loss_reduction_ci_high": (
                        log_loss_ci_high
                    ),
                    "participant_log_loss_reduction_bootstrap_p": (
                        log_loss_bootstrap_p
                    ),
                }
            )
    return pd.DataFrame(rows)


def _audit_full_specification(split_metrics: pd.DataFrame) -> pd.DataFrame:
    """Verify that the both-cues rows reproduce the focal stored results."""
    sources = {
        "weighted_l1": (
            BRADLEY_TERRY_DIR
            / "large_margin_l1"
            / "results"
            / "split_metrics.csv"
        ),
        "conditional_bt": (
            BRADLEY_TERRY_DIR / "results" / "split_metrics.csv"
        ),
    }
    rows: list[dict] = []
    metric_columns = (
        "train_accuracy",
        "test_accuracy",
        "train_log_loss",
        "test_log_loss",
        "train_brier_score",
        "test_brier_score",
    )
    for model, path in sources.items():
        expected = pd.read_csv(path)
        expected = expected[
            expected["scenario"] == "climate_with_party"
        ].set_index(["split", "seed"])
        observed = split_metrics[
            (split_metrics["model"] == model)
            & (
                split_metrics["feature_set"]
                == "demographics_both"
            )
        ].set_index(["split", "seed"])
        if not expected.index.equals(observed.index):
            raise RuntimeError(f"Stored split rows do not align for {model}")
        for split_seed in expected.index:
            row = {
                "model": model,
                "split": int(split_seed[0]),
                "seed": int(split_seed[1]),
            }
            for column in metric_columns:
                difference = float(
                    observed.loc[split_seed, column]
                    - expected.loc[split_seed, column]
                )
                row[f"{column}_difference"] = difference
                if not np.isclose(difference, 0.0, atol=1e-12, rtol=0.0):
                    raise RuntimeError(
                        f"Full-specification audit failed: "
                        f"{model}/{split_seed}/{column}={difference}"
                    )
            rows.append(row)
    return pd.DataFrame(rows)


def _plot(summary: pd.DataFrame, output_path: Path) -> None:
    """Plot held-out accuracy for the four feature sets and two models."""
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.8), sharey=True)
    colors = ("#0F766E", "#C2413B", "#D97706", "#355C9A")
    x = np.arange(len(FEATURE_SETS))
    for axis, model in zip(axes, MODEL_ORDER):
        part = summary[summary["model"] == model].set_index("feature_set")
        means = np.array(
            [
                part.loc[feature_set, "mean_test_accuracy"]
                for feature_set in FEATURE_SETS
            ]
        )
        errors = np.array(
            [
                part.loc[feature_set, "sd_test_accuracy"]
                for feature_set in FEATURE_SETS
            ]
        )
        bars = axis.bar(
            x,
            means,
            yerr=errors,
            color=colors,
            edgecolor="white",
            linewidth=0.8,
            capsize=3,
        )
        axis.axhline(0.5, color="#666666", linestyle="--", linewidth=1)
        axis.set_title(MODEL_LABELS[model], weight="bold")
        axis.set_xticks(
            x,
            ("Demographics", "+ Party", "+ Concern", "+ Both"),
            rotation=18,
            ha="right",
        )
        axis.set_ylim(0.5, 0.76)
        axis.grid(axis="y", color="#D1D5DB", linewidth=0.7, alpha=0.7)
        axis.set_axisbelow(True)
        for bar, value, error in zip(bars, means, errors):
            axis.text(
                bar.get_x() + bar.get_width() / 2,
                value + error + 0.006,
                f"{value:.3f}",
                ha="center",
                va="bottom",
                fontsize=9,
                weight="bold",
            )
    axes[0].set_ylabel("Mean test accuracy")
    fig.suptitle(
        "Predictive Information in the Both-Cues Climate Assembly",
        weight="bold",
        y=1.01,
    )
    fig.tight_layout()
    fig.savefig(output_path, dpi=300, bbox_inches="tight")
    fig.savefig(output_path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)


def _write_results(
    summary: pd.DataFrame,
    contrasts: pd.DataFrame,
    path: Path,
) -> None:
    """Write a compact human-readable report."""
    lines = [
        "# Both-cues feature ablation",
        "",
        (
            "All specifications use the same 20 reproducible 85/15 "
            "respondent-level splits from the both-cues Climate Assembly."
        ),
        "",
        "## Test accuracy",
        "",
        "| Model | Feature set | Parameters | Train accuracy | Test accuracy | Test log loss |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        lines.append(
            f"| {MODEL_LABELS[row['model']]} | "
            f"{FEATURE_LABELS[row['feature_set']]} | "
            f"{row['model_parameters']} | "
            f"{row['mean_train_accuracy']:.3f} | "
            f"{row['mean_test_accuracy']:.3f} | "
            f"{row['mean_test_log_loss']:.3f} |"
        )
    lines.extend(
        [
            "",
            "## Paired incremental-cue contrasts",
            "",
            (
                "Positive accuracy gain and positive log-loss reduction favor "
                "the enhanced feature set. Confidence intervals are percentile "
                "intervals from a participant-clustered bootstrap of paired "
                "test predictions."
            ),
            "",
            "| Model | Contrast | Accuracy gain | 95% CI | Log-loss reduction | 95% CI |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    primary = contrasts[
        contrasts["contrast"].isin(("both_vs_party", "both_vs_concern"))
    ]
    for row in primary.to_dict("records"):
        lines.append(
            f"| {MODEL_LABELS[row['model']]} | "
            f"{row['contrast_label']} | "
            f"{row['participant_mean_accuracy_gain']:+.3f} | "
            f"[{row['participant_accuracy_gain_ci_low']:+.3f}, "
            f"{row['participant_accuracy_gain_ci_high']:+.3f}] | "
            f"{row['participant_mean_log_loss_reduction']:+.3f} | "
            f"[{row['participant_log_loss_reduction_ci_low']:+.3f}, "
            f"{row['participant_log_loss_reduction_ci_high']:+.3f}] |"
        )
    lines.extend(
        [
            "",
            (
                "The bootstrap treats the participant as the clustering unit "
                "and averages repeated held-out predictions within participant. "
                "It is a paired predictive diagnostic rather than a population "
                "causal estimand."
            ),
            "",
        ]
    )
    path.write_text("\n".join(lines))


def run_experiment(
    *,
    comparisons_path: str | Path = ANALYSIS_DIR / "data" / "comparisons.csv",
    output_dir: str | Path = HERE / "results",
    split_count: int = DEFAULT_SPLITS,
    test_fraction: float = DEFAULT_TEST_FRACTION,
    seed: int = DEFAULT_SEED,
    bootstrap_samples: int = DEFAULT_BOOTSTRAP_SAMPLES,
    bootstrap_seed: int = DEFAULT_BOOTSTRAP_SEED,
    l1_regularization: float = DEFAULT_L1_REGULARIZATION,
    l1_margin: float = DEFAULT_L1_MARGIN,
    bt_c: float = DEFAULT_BT_C,
) -> dict:
    """Run all nested feature specifications on shared participant splits."""
    if split_count <= 0 or not 0 < test_fraction < 1:
        raise ValueError("Split count and test fraction are invalid")
    if bootstrap_samples < 100:
        raise ValueError("At least 100 bootstrap samples are required")

    data = load_scenario(
        comparisons_path,
        "climate_with_party",
        task_scope="direct",
    )
    if tuple(data.attributes) != FEATURE_SETS["demographics_both"]:
        raise RuntimeError(
            "Both-cues data attributes do not match the ablation definition"
        )
    participant_all, candidate1_all, candidate2_all, outcomes = (
        data.profiles()
    )
    l1_designs = {
        feature_set: build_l1_design(
            _profile_subset(participant_all, attributes),
            _profile_subset(candidate1_all, attributes),
            _profile_subset(candidate2_all, attributes),
            attributes,
        )
        for feature_set, attributes in FEATURE_SETS.items()
    }
    category_profiles = {
        feature_set: pd.concat(
            [
                _profile_subset(participant_all, attributes),
                _profile_subset(candidate1_all, attributes),
                _profile_subset(candidate2_all, attributes),
            ],
            ignore_index=True,
        )
        for feature_set, attributes in FEATURE_SETS.items()
    }

    split_rows: list[dict] = []
    prediction_rows: list[dict] = []
    weight_rows: list[dict] = []
    coefficient_rows: list[dict] = []
    for split in range(split_count):
        split_seed = seed + split
        train_mask, test_mask = respondent_split(
            data,
            test_fraction=test_fraction,
            seed=split_seed,
        )
        test_indices = np.flatnonzero(test_mask)
        for feature_set, attributes in FEATURE_SETS.items():
            l1_predictor = fit_large_margin_l1(
                l1_designs[feature_set],
                outcomes,
                training_mask=train_mask,
                regularization_strength=l1_regularization,
                margin=l1_margin,
            )
            l1_raw_scores = l1_predictor.decision_function(
                l1_designs[feature_set]
            )
            l1_scores = l1_predictor.probability_score(
                l1_designs[feature_set]
            )
            l1_train = _metrics(
                data,
                train_mask,
                l1_scores[train_mask],
                outcomes[train_mask],
            )
            l1_test = _metrics(
                data,
                test_mask,
                l1_scores[test_mask],
                outcomes[test_mask],
            )
            raw_test_accuracy = symmetric_accuracy(
                outcomes[test_mask],
                l1_raw_scores[test_mask],
            )[0]
            if l1_test["accuracy"] != raw_test_accuracy:
                raise RuntimeError(
                    "L1 probability calibration changed hard predictions"
                )
            split_rows.append(
                {
                    "model": "weighted_l1",
                    "feature_set": feature_set,
                    "split": split,
                    "seed": split_seed,
                    "condition": data.condition,
                    "task_scope": "direct",
                    "split_unit": "respondent",
                    "attributes": "|".join(attributes),
                    "attribute_count": len(attributes),
                    "model_parameters": len(attributes),
                    "regularization": l1_regularization,
                    "interaction_mode": "order_aware_weighted_l1_hinge",
                    "total_rows": len(data.frame),
                    "total_respondents": int(
                        np.unique(data.respondent_ids).size
                    ),
                    **{
                        f"train_{key}": value
                        for key, value in l1_train.items()
                    },
                    **{
                        f"test_{key}": value
                        for key, value in l1_test.items()
                    },
                    "generalization_gap": (
                        l1_train["accuracy"] - l1_test["accuracy"]
                    ),
                }
            )
            prediction_rows.extend(
                _prediction_rows(
                    model="weighted_l1",
                    feature_set=feature_set,
                    split=split,
                    seed=split_seed,
                    comparison_indices=test_indices,
                    respondent_ids=data.respondent_ids[test_mask],
                    outcomes=outcomes[test_mask],
                    scores=l1_scores[test_mask],
                )
            )
            for attribute, weight in zip(
                attributes,
                l1_predictor.weights,
            ):
                weight_rows.append(
                    {
                        "model": "weighted_l1",
                        "feature_set": feature_set,
                        "split": split,
                        "seed": split_seed,
                        "attribute": attribute,
                        "weight": float(weight),
                    }
                )

            participant_train = _profile_subset(
                participant_all.loc[train_mask],
                attributes,
            )
            candidate1_train = _profile_subset(
                candidate1_all.loc[train_mask],
                attributes,
            )
            candidate2_train = _profile_subset(
                candidate2_all.loc[train_mask],
                attributes,
            )
            participant_test = _profile_subset(
                participant_all.loc[test_mask],
                attributes,
            )
            candidate1_test = _profile_subset(
                candidate1_all.loc[test_mask],
                attributes,
            )
            candidate2_test = _profile_subset(
                candidate2_all.loc[test_mask],
                attributes,
            )
            bt_predictor = ConditionalBradleyTerryTrainer(
                attributes=attributes,
                interaction_mode="same_attribute",
                regularization_c=bt_c,
            ).fit(
                participant_train,
                candidate1_train,
                candidate2_train,
                outcomes[train_mask],
                category_profiles=category_profiles[feature_set],
            )
            bt_train_scores = bt_predictor.decision_function(
                participant_train,
                candidate1_train,
                candidate2_train,
            )
            bt_test_scores = bt_predictor.decision_function(
                participant_test,
                candidate1_test,
                candidate2_test,
            )
            bt_train = _metrics(
                data,
                train_mask,
                bt_train_scores,
                outcomes[train_mask],
            )
            bt_test = _metrics(
                data,
                test_mask,
                bt_test_scores,
                outcomes[test_mask],
            )
            split_rows.append(
                {
                    "model": "conditional_bt",
                    "feature_set": feature_set,
                    "split": split,
                    "seed": split_seed,
                    "condition": data.condition,
                    "task_scope": "direct",
                    "split_unit": "respondent",
                    "attributes": "|".join(attributes),
                    "attribute_count": len(attributes),
                    "model_parameters": len(
                        bt_predictor.design_feature_names
                    ),
                    "regularization": bt_c,
                    "interaction_mode": "same_attribute",
                    "total_rows": len(data.frame),
                    "total_respondents": int(
                        np.unique(data.respondent_ids).size
                    ),
                    **{
                        f"train_{key}": value
                        for key, value in bt_train.items()
                    },
                    **{
                        f"test_{key}": value
                        for key, value in bt_test.items()
                    },
                    "generalization_gap": (
                        bt_train["accuracy"] - bt_test["accuracy"]
                    ),
                }
            )
            prediction_rows.extend(
                _prediction_rows(
                    model="conditional_bt",
                    feature_set=feature_set,
                    split=split,
                    seed=split_seed,
                    comparison_indices=test_indices,
                    respondent_ids=data.respondent_ids[test_mask],
                    outcomes=outcomes[test_mask],
                    scores=bt_test_scores,
                )
            )
            for parameter, value in bt_predictor.coefficients.items():
                coefficient_rows.append(
                    {
                        "model": "conditional_bt",
                        "feature_set": feature_set,
                        "split": split,
                        "seed": split_seed,
                        "parameter": parameter,
                        "coefficient": float(value),
                    }
                )

    split_metrics = pd.DataFrame(split_rows)
    predictions = pd.DataFrame(prediction_rows)
    weights = pd.DataFrame(weight_rows)
    coefficients = pd.DataFrame(coefficient_rows)
    expected_split_rows = len(MODEL_ORDER) * len(FEATURE_SETS) * split_count
    if len(split_metrics) != expected_split_rows:
        raise RuntimeError(
            f"Expected {expected_split_rows} split rows, got "
            f"{len(split_metrics)}"
        )
    summary = _summarize(split_metrics)
    split_contrasts = _split_contrasts(split_metrics)
    participant_contrasts = _participant_contrasts(predictions)
    contrast_summary = _contrast_summary(
        split_contrasts,
        participant_contrasts,
        bootstrap_samples=bootstrap_samples,
        bootstrap_seed=bootstrap_seed,
    )
    audit = _audit_full_specification(split_metrics)

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    split_metrics.to_csv(destination / "split_metrics.csv", index=False)
    predictions.to_csv(destination / "test_predictions.csv", index=False)
    weights.to_csv(destination / "weighted_l1_weights.csv", index=False)
    coefficients.to_csv(
        destination / "conditional_bt_coefficients.csv",
        index=False,
    )
    summary.to_csv(destination / "summary.csv", index=False)
    split_contrasts.to_csv(
        destination / "split_contrasts.csv",
        index=False,
    )
    participant_contrasts.to_csv(
        destination / "participant_contrasts.csv",
        index=False,
    )
    contrast_summary.to_csv(
        destination / "contrast_summary.csv",
        index=False,
    )
    audit.to_csv(destination / "full_specification_audit.csv", index=False)
    _write_results(summary, contrast_summary, destination / "RESULTS.md")
    _plot(summary, destination / "both_cues_predictive_information.png")
    # Preserve the original output name for existing references while using
    # the corrected label placement and paper-facing title.
    _plot(summary, destination / "both_cues_feature_ablation.png")
    paper_figure = (
        ROOT
        / "aaai"
        / "figures"
        / "appendix_both_cues_predictive_information.png"
    )
    paper_figure.parent.mkdir(parents=True, exist_ok=True)
    _plot(summary, paper_figure)
    metadata = {
        "scenario": "climate_with_party",
        "condition": data.condition,
        "models": list(MODEL_ORDER),
        "feature_sets": {
            key: list(value) for key, value in FEATURE_SETS.items()
        },
        "split_unit": "respondent",
        "splits": split_count,
        "test_fraction": test_fraction,
        "seed": seed,
        "task_scope": "direct",
        "l1": {
            "regularization_strength": l1_regularization,
            "margin": l1_margin,
        },
        "conditional_bt": {
            "interaction_mode": "same_attribute",
            "regularization_c": bt_c,
            "fit_intercept": False,
        },
        "bootstrap": {
            "unit": "participant",
            "samples": bootstrap_samples,
            "seed": bootstrap_seed,
            "note": (
                "Repeated held-out predictions are averaged within respondent "
                "before percentile resampling."
            ),
        },
        "full_specification_audit": (
            "Exact match to stored weighted-L1 and conditional-BT metrics "
            "within numerical tolerance."
        ),
    }
    (destination / "metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    return {
        "output_dir": str(destination.resolve()),
        "split_rows": len(split_metrics),
        "prediction_rows": len(predictions),
        "participant_contrast_rows": len(participant_contrasts),
        "summary": summary.to_dict("records"),
        "primary_contrasts": contrast_summary[
            contrast_summary["contrast"].isin(
                ("both_vs_party", "both_vs_concern")
            )
        ].to_dict("records"),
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
    parser.add_argument("--splits", type=int, default=DEFAULT_SPLITS)
    parser.add_argument(
        "--test-fraction",
        type=float,
        default=DEFAULT_TEST_FRACTION,
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--bootstrap-samples",
        type=int,
        default=DEFAULT_BOOTSTRAP_SAMPLES,
    )
    parser.add_argument(
        "--bootstrap-seed",
        type=int,
        default=DEFAULT_BOOTSTRAP_SEED,
    )
    return parser.parse_args()


if __name__ == "__main__":
    arguments = _parse_args()
    print(
        json.dumps(
            run_experiment(
                comparisons_path=arguments.data,
                output_dir=arguments.output_dir,
                split_count=arguments.splits,
                test_fraction=arguments.test_fraction,
                seed=arguments.seed,
                bootstrap_samples=arguments.bootstrap_samples,
                bootstrap_seed=arguments.bootstrap_seed,
            ),
            indent=2,
        )
    )
