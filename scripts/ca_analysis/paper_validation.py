"""Numerically audit generated outputs against the values reported in the paper."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .config import FIGURES_DIR, MODEL_RESULTS_DIR, REPORTS_DIR, TABLES_DIR


ROUNDING_TOLERANCE = 0.00051

PREDICTIVE_TARGETS = {
    "general": {
        "attribute_match_count": (0.669, 0.666),
        "party_match_else_random": (0.633, 0.634),
        "amce_matching_tree": (0.705, 0.697),
        "weighted_l1": (0.732, 0.725),
        "weighted_l2": (0.729, 0.724),
        "conditional_bt": (0.772, 0.738),
    },
    "climate": {
        "attribute_match_count": (0.648, 0.652),
        "climate_match_else_random": (0.644, 0.646),
        "amce_matching_tree": (0.711, 0.711),
        "weighted_l1": (0.760, 0.758),
        "weighted_l2": (0.740, 0.736),
        "conditional_bt": (0.802, 0.777),
    },
    "climate_with_party": {
        "attribute_match_count": (0.635, 0.635),
        "party_match_else_random": (0.596, 0.594),
        "amce_matching_tree": (0.658, 0.656),
        "weighted_l1": (0.692, 0.687),
        "weighted_l2": (0.687, 0.682),
        "conditional_bt": (0.749, 0.710),
    },
}

SAMPLING_TARGETS = {
    "uniform_random": (
        0.0939295395308427,
        0.0867940920938314,
        0.0309817549956559,
        0.1723783666377063,
    ),
    "demographic_quotas": (
        0.0944796698523023,
        0.0897263249348392,
        0.0279322328410078,
        0.1852736750651607,
    ),
    "demographic_plus_party_quotas": (
        0.0909836663770633,
        0.0867940920938314,
        0.0371752823631624,
        0.1647263249348392,
    ),
    "all_observed_quotas": (
        0.0352741963509991,
        0.0367940920938314,
        0.0152910512597741,
        0.0597089487402259,
    ),
}

L1_WEIGHT_TARGETS = {
    "general": [0.071, 0.221, 0.041, 0.072, 0.027, 0.163, 0.125, 0.278],
    "climate": [0.054, 0.144, 0.043, 0.059, 0.015, 0.121, 0.104, 0.460],
    "climate_with_party": [
        0.027, 0.142, 0.011, 0.051, 0.021, 0.134, 0.082, 0.191, 0.340
    ],
}

REQUIRED_FIGURES = (
    "amce_by_condition.png",
    "appendix_filtered_age.png",
    "appendix_filtered_gender.png",
    "appendix_heatmap_general_age_group.png",
    "appendix_heatmap_climate_climate_concern.png",
    "appendix_heatmap_general_political_alignment.png",
    "sampling_climate_tv_first_survey.png",
    "sampling_robustness_distributions_first_survey.png",
    "appendix_predictive_train_test.png",
    "appendix_both_cues_predictive_information.png",
    "appendix_participant_consistency.png",
)


def _assert_close(actual: float, expected: float, label: str, tolerance: float) -> None:
    if not np.isclose(actual, expected, atol=tolerance, rtol=0.0):
        raise RuntimeError(f"{label}: expected {expected}, found {actual}")


def _validate_predictive() -> int:
    summary = pd.read_csv(TABLES_DIR / "predictive_model_summary.csv")
    checks = 0
    for scenario, targets in PREDICTIVE_TARGETS.items():
        for model, (train_target, test_target) in targets.items():
            row = summary[
                (summary["scenario"] == scenario) & (summary["model"] == model)
            ]
            if len(row) != 1:
                raise RuntimeError(f"Missing predictive result: {scenario}/{model}")
            values = row.iloc[0]
            _assert_close(
                float(values["mean_train_accuracy"]),
                train_target,
                f"{scenario}/{model} train accuracy",
                ROUNDING_TOLERANCE,
            )
            _assert_close(
                float(values["mean_test_accuracy"]),
                test_target,
                f"{scenario}/{model} test accuracy",
                ROUNDING_TOLERANCE,
            )
            checks += 2
    return checks


def _validate_amce() -> int:
    primary = pd.read_csv(TABLES_DIR / "amce_primary_all.csv")
    targets = {
        ("general_with_party", "political_alignment"): -0.33443632045994254,
        ("climate_without_party", "climate_concern"): -0.3239185037572134,
    }
    for key, target in targets.items():
        row = primary[
            (primary["condition"] == key[0]) & (primary["attribute"] == key[1])
        ]
        if len(row) != 1:
            raise RuntimeError(f"Missing AMCE result: {key}")
        _assert_close(float(row.iloc[0]["estimate"]), target, str(key), 1e-12)
    contrast = pd.read_csv(TABLES_DIR / "amce_joint_party_concern_contrast.csv")
    _assert_close(
        float(contrast.iloc[0]["estimate"]),
        -0.04469833095758324,
        "both-cues party-minus-concern AMCE",
        1e-12,
    )
    return 3


def _validate_sampling() -> int:
    summary = pd.read_csv(TABLES_DIR / "sampling_tv_summary_first_survey.csv")
    summary = summary.set_index("method")
    for method, targets in SAMPLING_TARGETS.items():
        for statistic, target in zip(("mean", "median", "p05", "p95"), targets):
            _assert_close(
                float(summary.loc[method, statistic]),
                target,
                f"sampling/{method}/{statistic}",
                1e-12,
            )
    robustness = pd.read_csv(
        TABLES_DIR / "sampling_robustness_summary_first_survey.csv"
    )
    expected_grid = 4 * 3 * 4 + 4
    if len(robustness) != expected_grid:
        raise RuntimeError(
            f"Robustness grid has {len(robustness)} rows; expected {expected_grid}"
        )
    direct = robustness[robustness["method"] == "all_observed_quotas"]
    uniform = robustness[robustness["method"] == "uniform_random"].set_index(
        "panel_size"
    )
    for row in direct.itertuples(index=False):
        if row.mean_tv >= uniform.loc[row.panel_size, "mean_tv"]:
            raise RuntimeError("A direct-concern robustness cell exceeds uniform TV")
    plotted = robustness[robustness["method"].isin(SAMPLING_TARGETS)]
    expected_plotted_rows = 4 + 3 * 4 * 3
    if len(plotted) != expected_plotted_rows:
        raise RuntimeError(
            f"Plotted robustness grid has {len(plotted)} rows; "
            f"expected {expected_plotted_rows}"
        )
    if not (plotted["requested_panels"] == 50).all() or not (
        plotted["successful_panels"] == 50
    ).all():
        raise RuntimeError(
            "Every plotted robustness cell must contain 50 successful panels"
        )
    distributions = pd.read_csv(
        TABLES_DIR / "sampling_robustness_distribution_summary_first_survey.csv"
    )
    if len(distributions) != 3 * 4 * 4:
        raise RuntimeError(
            "Robustness distribution summary must contain 48 plotted cells"
        )
    if not (distributions["panels"] == 50).all():
        raise RuntimeError("Every box-and-whisker summary must use 50 panels")
    ordered_columns = ["minimum", "q1", "median", "q3", "maximum"]
    ordered = distributions[ordered_columns].to_numpy(dtype=float)
    if not (np.diff(ordered, axis=1) >= -1e-12).all():
        raise RuntimeError("Robustness distribution quantiles are not ordered")
    return (
        4 * len(SAMPLING_TARGETS) + len(direct) + len(plotted) + len(distributions)
    )


def _validate_l1_profiles() -> int:
    weights = pd.read_csv(MODEL_RESULTS_DIR / "weighted_l1" / "weights.csv")
    weights["normalized"] = weights["weight"] / weights.groupby(
        ["scenario", "split"]
    )["weight"].transform("sum")
    checks = 0
    for scenario, targets in L1_WEIGHT_TARGETS.items():
        mean = (
            weights[weights["scenario"] == scenario]
            .groupby("attribute", sort=False)["normalized"]
            .mean()
            .to_numpy()
        )
        if len(mean) != len(targets):
            raise RuntimeError(f"Weighted-L1 profile length changed for {scenario}")
        for index, (actual, expected) in enumerate(zip(mean, targets)):
            _assert_close(
                float(actual), expected, f"{scenario} L1 weight {index}", 0.00051
            )
            checks += 1
    return checks


def _validate_auxiliary() -> int:
    open_summary = json.loads((TABLES_DIR / "open_ended_summary.json").read_text())
    if open_summary["nonempty_responses"] != 261 or open_summary[
        "named_additional_theme"
    ] != 179:
        raise RuntimeError("Open-ended counts do not match the appendix")
    ablation = pd.read_csv(MODEL_RESULTS_DIR / "both_cues_ablation" / "summary.csv")
    if len(ablation) != 8:
        raise RuntimeError("Both-cues ablation must contain eight specifications")
    consistency = pd.read_csv(
        MODEL_RESULTS_DIR / "participant_consistency" / "accuracy_audit.csv"
    )
    if float(consistency["absolute_difference"].max()) > 1e-12:
        raise RuntimeError("Participant consistency does not reproduce accuracy")
    for filename in REQUIRED_FIGURES:
        path = FIGURES_DIR / filename
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"Required paper figure was not generated: {path}")
    return 2 + len(ablation) + len(REQUIRED_FIGURES)


def validate_paper_results() -> dict:
    """Run every paper-facing numerical and figure audit."""
    checks = {
        "amce": _validate_amce(),
        "predictive": _validate_predictive(),
        "sampling": _validate_sampling(),
        "weighted_l1_profiles": _validate_l1_profiles(),
        "auxiliary": _validate_auxiliary(),
    }
    result = {
        "status": "passed",
        "checks_by_section": checks,
        "total_checks": int(sum(checks.values())),
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "paper_alignment_audit.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
    return result
