"""Re-evaluate the legacy learned metric on the shared predictive-model splits."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit


HERE = Path(__file__).resolve().parent
ANALYSIS_DIR = HERE.parent
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from ca_analysis.config import CONDITIONS  # noqa: E402
from ca_analysis.structural import (  # noqa: E402
    build_choice_data,
    fit_weighted,
    respondent_splits,
    scores,
)


SCENARIO_BY_CONDITION = {
    "general_with_party": "general",
    "climate_without_party": "climate",
    "climate_with_party": "climate_with_party",
}


def _expected_calibration_error(probabilities: np.ndarray, y: np.ndarray) -> float:
    bin_indices = np.clip(
        np.searchsorted(np.linspace(0.0, 1.0, 11), probabilities, side="right") - 1,
        0,
        9,
    )
    value = 0.0
    for bin_index in range(10):
        in_bin = bin_indices == bin_index
        if in_bin.any():
            value += float(in_bin.mean()) * abs(
                float(probabilities[in_bin].mean()) - float(y[in_bin].mean())
            )
    return value


def _metrics(data, score: np.ndarray, mask: np.ndarray) -> dict[str, float | int]:
    selected_score = score[mask]
    signed_outcome = data.y[mask]
    y = (signed_outcome == 1).astype(int)
    ties = np.isclose(selected_score, 0.0, atol=1e-12, rtol=0.0)
    correct = ((selected_score > 0.0) == y.astype(bool)).astype(float)
    correct[ties] = 0.5
    probabilities = expit(selected_score)
    respondent_accuracy = (
        pd.DataFrame(
            {
                "respondent_id": data.respondent_ids[mask],
                "correct": correct,
            }
        )
        .groupby("respondent_id")["correct"]
        .mean()
    )
    return {
        "accuracy": float(correct.mean()),
        "respondent_accuracy": float(respondent_accuracy.mean()),
        "log_loss": float(
            np.logaddexp(0.0, -signed_outcome * selected_score).mean()
        ),
        "brier_score": float(np.mean((probabilities - y) ** 2)),
        "expected_calibration_error": _expected_calibration_error(
            probabilities, y
        ),
        "rows": int(mask.sum()),
        "respondents": int(len(respondent_accuracy)),
        "ties": int(ties.sum()),
    }


def evaluate_legacy_weighted_metric(
    comparisons_path: str | Path = ANALYSIS_DIR / "data" / "comparisons.csv",
    split_count: int = 20,
    test_fraction: float = 0.15,
    weights_output_path: str | Path | None = None,
) -> pd.DataFrame:
    """Return split metrics for the existing nonnegative weighted distance."""
    frame = pd.read_csv(comparisons_path, keep_default_na=False)
    rows: list[dict] = []
    weight_rows: list[dict] = []
    for condition, definition in CONDITIONS.items():
        features = list(definition["attributes"])
        data = build_choice_data(frame, condition, features)
        direct = data.task_types == "pairwise"
        for split, train_respondents, test_respondents in respondent_splits(
            data,
            split_count,
            test_fraction,
        ):
            train_mask = train_respondents & direct
            test_mask = test_respondents & direct
            parameters = fit_weighted(data, train_mask)
            for attribute, weight in zip(features, parameters):
                weight_rows.append(
                    {
                        "model": "weighted_l1",
                        "scenario": SCENARIO_BY_CONDITION[condition],
                        "condition": condition,
                        "split": split,
                        "seed": 20260719 + split,
                        "attribute": attribute,
                        "weight": float(weight),
                    }
                )
            with np.errstate(all="ignore"):
                score = scores(data, "weighted", parameters)
            if not np.isfinite(score).all() or not np.isfinite(parameters).all():
                raise FloatingPointError("Legacy metric produced non-finite values")
            train = _metrics(data, score, train_mask)
            test = _metrics(data, score, test_mask)
            rows.append(
                {
                    "model": "legacy_weighted_metric",
                    "model_family": "metric_representation",
                    "scenario": SCENARIO_BY_CONDITION[condition],
                    "condition": condition,
                    "split": split,
                    "seed": 20260719 + split,
                    "task_scope": "direct",
                    "split_unit": "respondent",
                    "attributes": "|".join(features),
                    "model_parameters": len(parameters),
                    **{f"train_{key}": value for key, value in train.items()},
                    **{f"test_{key}": value for key, value in test.items()},
                }
            )
    if weights_output_path is not None:
        destination = Path(weights_output_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(weight_rows).to_csv(destination, index=False)
    return pd.DataFrame(rows)
