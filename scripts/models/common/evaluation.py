"""Evaluation shared by every paper-facing predictive model."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import expit

from models.common.data import ChoiceDataset
from models.conditional_bt.model import symmetric_accuracy


def metrics(
    data: ChoiceDataset,
    mask: np.ndarray,
    scores: np.ndarray,
    outcomes: np.ndarray,
) -> dict[str, float | int]:
    """Return comparison- and respondent-level diagnostics for one split."""
    accuracy, correctness = symmetric_accuracy(outcomes, scores)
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
    signed_outcome = 2 * outcomes - 1
    probabilities = expit(scores)
    bin_indices = np.clip(
        np.searchsorted(
            np.linspace(0.0, 1.0, 11), probabilities, side="right"
        )
        - 1,
        0,
        9,
    )
    calibration_error = 0.0
    for bin_index in range(10):
        in_bin = bin_indices == bin_index
        if in_bin.any():
            calibration_error += float(in_bin.mean()) * abs(
                float(probabilities[in_bin].mean())
                - float(outcomes[in_bin].mean())
            )
    return {
        "accuracy": accuracy,
        "respondent_accuracy": float(respondent_accuracy.mean()),
        "log_loss": float(
            np.logaddexp(0.0, -signed_outcome * scores).mean()
        ),
        "brier_score": float(np.mean((probabilities - outcomes) ** 2)),
        "expected_calibration_error": calibration_error,
        "rows": int(mask.sum()),
        "respondents": int(len(respondent_accuracy)),
        "ties": int(
            np.isclose(scores, 0.0, atol=1e-12, rtol=0.0).sum()
        ),
        "candidate1_share": float(outcomes.mean()),
        "majority_side_accuracy": float(
            max(outcomes.mean(), 1.0 - outcomes.mean())
        ),
    }


def summarize(split_metrics: pd.DataFrame) -> pd.DataFrame:
    """Aggregate aligned split metrics by task environment."""
    rows: list[dict] = []
    for scenario, part in split_metrics.groupby("scenario", sort=False):
        first = part.iloc[0]
        rows.append(
            {
                "scenario": scenario,
                "condition": first["condition"],
                "label": first["label"],
                "task_scope": first["task_scope"],
                "interaction_mode": first["interaction_mode"],
                "attributes": first["attributes"],
                "attribute_count": int(first["attribute_count"]),
                "encoded_profile_features": int(
                    first["encoded_profile_features"]
                ),
                "model_parameters": int(first["model_parameters"]),
                "respondents": int(first["total_respondents"]),
                "comparisons": int(first["total_rows"]),
                "splits": len(part),
                "mean_train_accuracy": float(part["train_accuracy"].mean()),
                "sd_train_accuracy": float(
                    part["train_accuracy"].std(ddof=1)
                ),
                "mean_test_accuracy": float(part["test_accuracy"].mean()),
                "sd_test_accuracy": float(part["test_accuracy"].std(ddof=1)),
                "mean_train_respondent_accuracy": float(
                    part["train_respondent_accuracy"].mean()
                ),
                "mean_test_respondent_accuracy": float(
                    part["test_respondent_accuracy"].mean()
                ),
                "mean_generalization_gap": float(
                    (part["train_accuracy"] - part["test_accuracy"]).mean()
                ),
                "mean_train_log_loss": float(part["train_log_loss"].mean()),
                "mean_test_log_loss": float(part["test_log_loss"].mean()),
                "mean_train_brier_score": float(
                    part["train_brier_score"].mean()
                ),
                "mean_test_brier_score": float(
                    part["test_brier_score"].mean()
                ),
                "mean_train_expected_calibration_error": float(
                    part["train_expected_calibration_error"].mean()
                ),
                "mean_test_expected_calibration_error": float(
                    part["test_expected_calibration_error"].mean()
                ),
                "mean_test_majority_side_accuracy": float(
                    part["test_majority_side_accuracy"].mean()
                ),
            }
        )
    return pd.DataFrame(rows)
