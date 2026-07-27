"""Build the consolidated predictive-model registry and split audit."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
ANALYSIS_DIR = HERE.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.data import load_scenario, respondent_split  # noqa: E402


IDEAL_POINT_DIMS = tuple(range(2, 11))
MODEL_ORDER = (
    "weighted_l1",
    "category_metric",
    "sparse_cross_metric",
    "party_protected_l1",
    "climate_protected_l1",
    "attribute_match_count",
    "party_match_else_random",
    "climate_match_else_random",
    "amce_matching_tree",
    "regular_bt",
    "conditional_bt",
)
SCENARIO_ORDER = ("general", "climate", "climate_with_party")
SCENARIO_MODEL_ORDER = {
    "general": tuple(
        model
        for model in MODEL_ORDER
        if model not in {"climate_match_else_random", "climate_protected_l1"}
    ),
    "climate": tuple(
        model
        for model in MODEL_ORDER
        if model not in {"party_match_else_random", "party_protected_l1"}
    ),
    "climate_with_party": tuple(
        model
        for model in MODEL_ORDER
        if model != "climate_protected_l1"
    ),
}
MODEL_DETAILS = {
    "weighted_l1": {
        "family": "large_margin_metric",
        "description": (
            "Nonnegative weighted-L1 distance fitted with margin-one hinge loss"
        ),
        "notes": (
            "Backup-manuscript metric learner: alpha=0.01 L2 regularization, "
            "nonnegative attribute weights, and direct distance comparison. "
            "A training-only nuisance scale is used only for probability metrics."
        ),
    },
    "category_metric": {
        "family": "complex_metric",
        "description": (
            "Nonnegative category-pair distance with value-specific mismatch costs"
        ),
        "notes": (
            "Separate symmetric cost for every within-attribute category pair; "
            "L2 penalty selected on inner held-out training participants."
        ),
    },
    "sparse_cross_metric": {
        "family": "complex_metric",
        "description": (
            "Sparse category-specific metric with cross-attribute interactions"
        ),
        "notes": (
            "Includes category mismatch by other-attribute distance terms; "
            "L1 penalty selected on inner held-out training participants."
        ),
    },
    "party_protected_l1": {
        "family": "protected_weighted_l1",
        "description": (
            "Unique political-alignment match first; otherwise Weighted L1"
        ),
        "notes": (
            "Uses exactly the corresponding training-split Weighted L1 "
            "coefficients; only a unique party match can override its direction. "
            "In the joint task, fallback uses the full metric including climate."
        ),
    },
    "climate_protected_l1": {
        "family": "protected_weighted_l1",
        "description": (
            "Unique climate-concern match first; otherwise Weighted L1"
        ),
        "notes": (
            "Uses exactly the corresponding training-split Weighted L1 "
            "coefficients; only a unique climate match can override its direction."
        ),
    },
    "attribute_match_count": {
        "family": "unweighted_matching_rule",
        "description": (
            "Choose the candidate matching the participant on more visible "
            "attributes"
        ),
        "notes": (
            "All attributes receive equal weight; equal match counts are "
            "symmetric ties."
        ),
    },
    "party_match_else_random": {
        "family": "single_attribute_matching_rule",
        "description": (
            "Choose a unique political-alignment match; otherwise predict "
            "50/50"
        ),
        "notes": (
            "Returns 50/50 for every comparison when political alignment is "
            "not displayed."
        ),
    },
    "climate_match_else_random": {
        "family": "single_attribute_matching_rule",
        "description": (
            "Choose a unique climate-concern match; otherwise predict 50/50"
        ),
        "notes": (
            "Returns 50/50 for every comparison when climate concern is not "
            "displayed."
        ),
    },
    "amce_matching_tree": {
        "family": "ordered_matching_rule",
        "description": (
            "First unique participant-candidate match in decreasing "
            "training-AMCE magnitude order"
        ),
        "notes": (
            "AMCE order is recomputed from training respondents in every "
            "split; unresolved comparisons receive a symmetric tie."
        ),
    },
    "regular_bt": {
        "family": "bradley_terry",
        "description": "Regular Bradley-Terry with alternative main effects",
        "notes": (
            "Uses x_a-x_b; participant attributes are not included."
        ),
    },
    "conditional_bt": {
        "family": "conditional_bradley_terry",
        "description": (
            "Alternative main effects plus fixed same-attribute participant interactions"
        ),
        "notes": "L2 logistic fit with no intercept.",
    },
    "conditional_bt_full": {
        "family": "conditional_bradley_terry",
        "description": (
            "Alternative main effects plus all participant-by-alternative "
            "attribute interactions"
        ),
        "notes": (
            "Full p^T W d interaction matrix; L2 logistic fit with no intercept."
        ),
    },
    "conditional_bt_full_tuned": {
        "family": "conditional_bradley_terry",
        "description": (
            "Full participant-by-alternative interactions with nested "
            "participant-level L2 tuning"
        ),
        "notes": (
            "Full p^T W d interaction matrix; C selected by inner "
            "participant-held-out validation log loss inside every outer "
            "training split."
        ),
    },
    "mixed_logit": {
        "family": "mixed_logit",
        "description": (
            "Conditional-BT fixed effects plus correlated participant random slopes "
            "for same age, gender, and region"
        ),
        "notes": (
            "Test predictions integrate over the zero-mean random-effect distribution; "
            "training metrics condition on shrunk training-participant modes."
        ),
    },
}
MODEL_DETAILS.update(
    {
        f"ideal_point_k{latent_dim}": {
            "family": "ideal_point",
            "description": (
                "Attribute-informed participant and candidate latent maps "
                f"with k={latent_dim}"
            ),
            "notes": (
                f"k={latent_dim} dimension-search run; no respondent-ID embeddings."
            ),
        }
        for latent_dim in IDEAL_POINT_DIMS
    }
)


def _conditional_bt() -> pd.DataFrame:
    path = HERE / "results" / "split_metrics.csv"
    frame = pd.read_csv(path)
    frame["model"] = "conditional_bt"
    frame["model_family"] = "conditional_bradley_terry"
    frame["split_unit"] = "respondent"
    frame["latent_dim"] = np.nan
    frame["random_slopes"] = ""
    frame["nuisance_training_parameters"] = 0
    frame = frame.rename(
        columns={
            "train_expected_calibration_error": "train_ece_10",
            "test_expected_calibration_error": "test_ece_10",
        }
    )
    frame["result_source"] = str(path.relative_to(ANALYSIS_DIR))
    return frame


def _amce_matching_tree() -> pd.DataFrame:
    path = HERE / "amce_matching_tree" / "results" / "split_metrics.csv"
    frame = pd.read_csv(path)
    frame["model"] = "amce_matching_tree"
    frame["model_family"] = "ordered_matching_rule"
    frame["split_unit"] = "respondent"
    frame["latent_dim"] = np.nan
    frame["random_slopes"] = ""
    frame["nuisance_training_parameters"] = 1
    frame = frame.rename(
        columns={
            "train_expected_calibration_error": "train_ece_10",
            "test_expected_calibration_error": "test_ece_10",
        }
    )
    frame["result_source"] = str(path.relative_to(ANALYSIS_DIR))
    return frame


def _attribute_match_count() -> pd.DataFrame:
    path = HERE / "attribute_match_count" / "results" / "split_metrics.csv"
    frame = pd.read_csv(path)
    frame["model"] = "attribute_match_count"
    frame["model_family"] = "unweighted_matching_rule"
    frame["split_unit"] = "respondent"
    frame["latent_dim"] = np.nan
    frame["random_slopes"] = ""
    frame["nuisance_training_parameters"] = 1
    frame = frame.rename(
        columns={
            "train_expected_calibration_error": "train_ece_10",
            "test_expected_calibration_error": "test_ece_10",
        }
    )
    frame["result_source"] = str(path.relative_to(ANALYSIS_DIR))
    return frame


def _single_attribute_match() -> pd.DataFrame:
    path = HERE / "single_attribute_match" / "results" / "split_metrics.csv"
    frame = pd.read_csv(path)
    frame["model_family"] = "single_attribute_matching_rule"
    frame["split_unit"] = "respondent"
    frame["latent_dim"] = np.nan
    frame["random_slopes"] = ""
    frame["nuisance_training_parameters"] = 1
    frame = frame.rename(
        columns={
            "train_expected_calibration_error": "train_ece_10",
            "test_expected_calibration_error": "test_ece_10",
        }
    )
    frame["result_source"] = str(path.relative_to(ANALYSIS_DIR))
    return frame


def _conditional_bt_full() -> pd.DataFrame:
    path = HERE / "results_full" / "split_metrics.csv"
    frame = pd.read_csv(path)
    frame["model"] = "conditional_bt_full"
    frame["model_family"] = "conditional_bradley_terry"
    frame["split_unit"] = "respondent"
    frame["latent_dim"] = np.nan
    frame["random_slopes"] = ""
    frame["nuisance_training_parameters"] = 0
    frame = frame.rename(
        columns={
            "train_expected_calibration_error": "train_ece_10",
            "test_expected_calibration_error": "test_ece_10",
        }
    )
    frame["result_source"] = str(path.relative_to(ANALYSIS_DIR))
    return frame


def _conditional_bt_full_tuned() -> pd.DataFrame:
    path = HERE / "results_full_tuned" / "split_metrics.csv"
    frame = pd.read_csv(path)
    frame["model"] = "conditional_bt_full_tuned"
    frame["model_family"] = "conditional_bradley_terry"
    frame["split_unit"] = "respondent"
    frame["latent_dim"] = np.nan
    frame["random_slopes"] = ""
    frame["nuisance_training_parameters"] = 0
    frame = frame.rename(
        columns={
            "train_expected_calibration_error": "train_ece_10",
            "test_expected_calibration_error": "test_ece_10",
        }
    )
    frame["result_source"] = str(path.relative_to(ANALYSIS_DIR))
    return frame


def _subtracted_profile_bt() -> pd.DataFrame:
    path = (
        HERE
        / "subtracted_profile_bt"
        / "results"
        / "split_metrics.csv"
    )
    frame = pd.read_csv(path)
    frame["model"] = "regular_bt"
    frame["model_family"] = "bradley_terry"
    frame["split_unit"] = "respondent"
    frame["latent_dim"] = np.nan
    frame["random_slopes"] = ""
    frame["nuisance_training_parameters"] = 0
    frame = frame.rename(
        columns={
            "train_expected_calibration_error": "train_ece_10",
            "test_expected_calibration_error": "test_ece_10",
        }
    )
    frame["result_source"] = str(path.relative_to(ANALYSIS_DIR))
    return frame


def _mixed_logit() -> pd.DataFrame:
    path = HERE / "mixed_logit" / "results" / "split_metrics.csv"
    frame = pd.read_csv(path)
    frame["model_family"] = "mixed_logit"
    frame["split_unit"] = "respondent"
    frame["latent_dim"] = np.nan
    frame["model_parameters"] = (
        frame["fixed_parameters"] + frame["population_covariance_parameters"]
    )
    frame["nuisance_training_parameters"] = frame[
        "training_random_effect_modes"
    ]
    frame["result_source"] = str(path.relative_to(ANALYSIS_DIR))
    return frame


def _ideal_point(latent_dim: int) -> pd.DataFrame:
    result_directory = "results" if latent_dim == 2 else f"results_k{latent_dim}"
    path = HERE / "ideal_point" / result_directory / "split_metrics.csv"
    frame = pd.read_csv(path)
    if not frame["latent_dim"].eq(latent_dim).all():
        raise RuntimeError(
            f"Ideal-point result at {path} is not consistently k={latent_dim}"
        )
    frame["model"] = f"ideal_point_k{latent_dim}"
    frame["model_family"] = "ideal_point"
    frame["split_unit"] = "respondent"
    frame["random_slopes"] = ""
    frame["nuisance_training_parameters"] = 0
    frame["result_source"] = str(path.relative_to(ANALYSIS_DIR))
    return frame


def _large_margin_l1() -> pd.DataFrame:
    path = HERE / "large_margin_l1" / "results" / "split_metrics.csv"
    frame = pd.read_csv(path)
    frame["model"] = "weighted_l1"
    frame["model_family"] = "large_margin_metric"
    frame["split_unit"] = "respondent"
    frame["latent_dim"] = np.nan
    frame["random_slopes"] = ""
    frame["nuisance_training_parameters"] = 1
    frame = frame.rename(
        columns={
            "train_expected_calibration_error": "train_ece_10",
            "test_expected_calibration_error": "test_ece_10",
        }
    )
    frame["result_source"] = str(path.relative_to(ANALYSIS_DIR))
    return frame


def _protected_l1() -> pd.DataFrame:
    path = HERE / "protected_l1" / "results" / "split_metrics.csv"
    frame = pd.read_csv(path)
    frame["model_family"] = "protected_weighted_l1"
    frame["split_unit"] = "respondent"
    frame["latent_dim"] = np.nan
    frame["random_slopes"] = ""
    frame["nuisance_training_parameters"] = 0
    frame = frame.rename(
        columns={
            "train_expected_calibration_error": "train_ece_10",
            "test_expected_calibration_error": "test_ece_10",
        }
    )
    frame["result_source"] = str(path.relative_to(ANALYSIS_DIR))
    return frame


def _complex_metrics() -> pd.DataFrame:
    selected_frames: list[pd.DataFrame] = []
    specifications = (
        (
            HERE
            / "complex_metric"
            / "results_category_tuned"
            / "split_metrics.csv",
            "nonnegative_category_metric",
            "category_metric",
        ),
        (
            HERE
            / "complex_metric"
            / "results_sparse"
            / "split_metrics.csv",
            "sparse_category_cross_metric",
            "sparse_cross_metric",
        ),
    )
    for path, source_model, registry_model in specifications:
        frame = pd.read_csv(path)
        frame = frame[frame["model"] == source_model].copy()
        frame["model"] = registry_model
        frame["model_family"] = "complex_metric"
        frame["split_unit"] = "respondent"
        frame["latent_dim"] = np.nan
        frame["random_slopes"] = ""
        frame["nuisance_training_parameters"] = 0
        frame = frame.rename(
            columns={
                "train_expected_calibration_error": "train_ece_10",
                "test_expected_calibration_error": "test_ece_10",
            }
        )
        frame["result_source"] = str(path.relative_to(ANALYSIS_DIR))
        selected_frames.append(frame)
    return pd.concat(selected_frames, ignore_index=True)


def _standardize(frame: pd.DataFrame) -> pd.DataFrame:
    if "selected_regularization_c" not in frame:
        frame = frame.copy()
        frame["selected_regularization_c"] = np.nan
    columns = [
        "model",
        "model_family",
        "scenario",
        "condition",
        "split",
        "seed",
        "task_scope",
        "split_unit",
        "attributes",
        "model_parameters",
        "nuisance_training_parameters",
        "latent_dim",
        "random_slopes",
        "selected_regularization_c",
        "total_rows",
        "total_respondents",
        "train_accuracy",
        "train_respondent_accuracy",
        "train_log_loss",
        "train_brier_score",
        "train_ece_10",
        "train_rows",
        "train_respondents",
        "test_accuracy",
        "test_respondent_accuracy",
        "test_log_loss",
        "test_brier_score",
        "test_ece_10",
        "test_rows",
        "test_respondents",
        "result_source",
    ]
    missing = [column for column in columns if column not in frame]
    if missing:
        raise ValueError(f"Model results are missing registry columns: {missing}")
    return frame.loc[:, columns].copy()


def _validate_splits(frame: pd.DataFrame) -> None:
    expected_cells = {
        (model, scenario)
        for scenario, models in SCENARIO_MODEL_ORDER.items()
        for model in models
    }
    expected_rows = len(expected_cells) * 20
    if len(frame) != expected_rows:
        raise RuntimeError(
            f"Expected {expected_rows} model-scenario-split rows, found {len(frame)}"
        )
    counts = frame.groupby(["model", "scenario"])["split"].nunique()
    if set(counts.index) != expected_cells:
        raise RuntimeError("Predictive registry has unexpected model-scenario cells")
    if not counts.eq(20).all():
        raise RuntimeError("Every model-scenario cell must contain exactly 20 splits")
    for columns in (
        ["train_rows", "test_rows"],
        ["train_respondents", "test_respondents"],
    ):
        aligned = frame.groupby(["scenario", "split"])[columns].nunique()
        if not aligned.eq(1).all().all():
            raise RuntimeError(
                f"Models do not share identical scenario/split counts: {columns}"
            )
    numeric = frame.select_dtypes(include=[np.number])
    optional_numeric = ["latent_dim", "selected_regularization_c"]
    if not np.isfinite(numeric.drop(columns=optional_numeric)).all().all():
        raise RuntimeError("Predictive model registry contains non-finite metrics")
    tuned = frame["model"].eq("conditional_bt_full_tuned")
    if (
        frame.loc[tuned, "selected_regularization_c"].isna().any()
        or not frame.loc[tuned, "selected_regularization_c"].gt(0).all()
        or frame.loc[~tuned, "selected_regularization_c"].notna().any()
    ):
        raise RuntimeError("Invalid tuned-regularization values in registry")
    for metric in (
        "train_accuracy",
        "test_accuracy",
        "train_brier_score",
        "test_brier_score",
        "train_ece_10",
        "test_ece_10",
    ):
        if not frame[metric].between(0.0, 1.0).all():
            raise RuntimeError(f"Out-of-range metric: {metric}")


def _validate_participant_disjointness(frame: pd.DataFrame) -> None:
    """Reconstruct every split and reject respondent leakage or count drift."""
    comparisons_path = ANALYSIS_DIR / "data" / "comparisons.csv"
    reference_model = MODEL_ORDER[0]
    for scenario in SCENARIO_ORDER:
        data = load_scenario(comparisons_path, scenario, task_scope="direct")
        scenario_metrics = frame[
            (frame["model"] == reference_model)
            & (frame["scenario"] == scenario)
        ].set_index("split")
        for split in range(20):
            train_mask, test_mask = respondent_split(
                data,
                test_fraction=0.15,
                seed=20260719 + split,
            )
            train_ids = set(data.respondent_ids[train_mask])
            test_ids = set(data.respondent_ids[test_mask])
            if train_ids & test_ids:
                raise RuntimeError(
                    f"Respondent leakage in scenario={scenario}, split={split}"
                )
            expected = scenario_metrics.loc[split]
            observed_counts = (
                int(train_mask.sum()),
                int(test_mask.sum()),
                len(train_ids),
                len(test_ids),
            )
            recorded_counts = (
                int(expected["train_rows"]),
                int(expected["test_rows"]),
                int(expected["train_respondents"]),
                int(expected["test_respondents"]),
            )
            if observed_counts != recorded_counts:
                raise RuntimeError(
                    "Recorded split counts do not match reconstructed participant "
                    f"split for scenario={scenario}, split={split}"
                )


def _summarize(frame: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for (model, scenario), part in frame.groupby(
        ["model", "scenario"], sort=False
    ):
        first = part.iloc[0]
        details = MODEL_DETAILS[model]
        selected_regularization = part[
            "selected_regularization_c"
        ].dropna()
        row = {
            "model": model,
            "model_family": details["family"],
            "model_description": details["description"],
            "scenario": scenario,
            "condition": first["condition"],
            "task_scope": first["task_scope"],
            "split_unit": first["split_unit"],
            "attributes": first["attributes"],
            "model_parameters": int(first["model_parameters"]),
            "nuisance_training_parameters": int(
                first["nuisance_training_parameters"]
            ),
            "latent_dim": (
                ""
                if pd.isna(first["latent_dim"])
                else int(first["latent_dim"])
            ),
            "random_slopes": first["random_slopes"],
            "median_selected_regularization_c": (
                ""
                if selected_regularization.empty
                else float(selected_regularization.median())
            ),
            "respondents": int(first["total_respondents"]),
            "comparisons": int(first["total_rows"]),
            "splits": len(part),
            "test_fraction": 0.15,
            "mean_train_accuracy": float(part["train_accuracy"].mean()),
            "sd_train_accuracy": float(part["train_accuracy"].std(ddof=1)),
            "mean_test_accuracy": float(part["test_accuracy"].mean()),
            "sd_test_accuracy": float(part["test_accuracy"].std(ddof=1)),
            "mean_generalization_gap": float(
                (part["train_accuracy"] - part["test_accuracy"]).mean()
            ),
            "mean_train_log_loss": float(part["train_log_loss"].mean()),
            "sd_train_log_loss": float(part["train_log_loss"].std(ddof=1)),
            "mean_test_log_loss": float(part["test_log_loss"].mean()),
            "sd_test_log_loss": float(part["test_log_loss"].std(ddof=1)),
            "mean_train_brier_score": float(
                part["train_brier_score"].mean()
            ),
            "sd_train_brier_score": float(part["train_brier_score"].std(ddof=1)),
            "mean_test_brier_score": float(part["test_brier_score"].mean()),
            "sd_test_brier_score": float(part["test_brier_score"].std(ddof=1)),
            "mean_train_ece_10": float(part["train_ece_10"].mean()),
            "sd_train_ece_10": float(part["train_ece_10"].std(ddof=1)),
            "mean_test_ece_10": float(part["test_ece_10"].mean()),
            "sd_test_ece_10": float(part["test_ece_10"].std(ddof=1)),
            "result_source": first["result_source"],
            "notes": details["notes"],
        }
        rows.append(row)
    result = pd.DataFrame(rows)
    result["model"] = pd.Categorical(
        result["model"], categories=MODEL_ORDER, ordered=True
    )
    result["scenario"] = pd.Categorical(
        result["scenario"], categories=SCENARIO_ORDER, ordered=True
    )
    result = result.sort_values(["scenario", "model"]).reset_index(drop=True)
    result["model"] = result["model"].astype(str)
    result["scenario"] = result["scenario"].astype(str)
    return result


def _merge_participant_consistency(summary: pd.DataFrame) -> pd.DataFrame:
    """Attach respondent-level consistency summaries for the two focal models."""
    consistency_path = (
        HERE / "participant_consistency" / "results" / "summary.csv"
    )
    consistency = pd.read_csv(consistency_path)
    expected_cells = pd.MultiIndex.from_product(
        [
            ("weighted_l1", "conditional_bt"),
            SCENARIO_ORDER,
        ],
        names=["model", "scenario"],
    )
    observed_cells = pd.MultiIndex.from_frame(
        consistency[["model", "scenario"]]
    )
    if (
        len(consistency) != len(expected_cells)
        or consistency.duplicated(["model", "scenario"]).any()
        or set(observed_cells) != set(expected_cells)
    ):
        raise RuntimeError(
            "Participant-consistency summary must contain exactly one row "
            "for weighted_l1 and conditional_bt in every scenario"
        )

    consistency = consistency.rename(
        columns={
            "respondents_per_split": "test_respondents_per_split",
            "choices_per_respondent": "test_choices_per_respondent",
            "mean_strict_accuracy": "mean_test_strict_accuracy",
            "sd_strict_accuracy": "sd_test_strict_accuracy",
            "mean_symmetric_accuracy": "mean_test_symmetric_accuracy",
            "sd_symmetric_accuracy": "sd_test_symmetric_accuracy",
            "mean_tie_share": "mean_test_consistency_tie_share",
            "mean_majority_correct_share": (
                "mean_test_participant_majority_correct_share"
            ),
            "sd_majority_correct_share": (
                "sd_test_participant_majority_correct_share"
            ),
            "mean_at_least_80pct_correct_share": (
                "mean_test_participant_at_least_80pct_correct_share"
            ),
            "sd_at_least_80pct_correct_share": (
                "sd_test_participant_at_least_80pct_correct_share"
            ),
            "mean_perfect_share": "mean_test_participant_perfect_share",
            "sd_perfect_share": "sd_test_participant_perfect_share",
        }
    )
    consistency_columns = [
        "model",
        "scenario",
        "test_respondents_per_split",
        "test_choices_per_respondent",
        "mean_test_strict_accuracy",
        "sd_test_strict_accuracy",
        "mean_test_symmetric_accuracy",
        "sd_test_symmetric_accuracy",
        "mean_test_consistency_tie_share",
        "mean_test_participant_majority_correct_share",
        "sd_test_participant_majority_correct_share",
        "mean_test_participant_at_least_80pct_correct_share",
        "sd_test_participant_at_least_80pct_correct_share",
        "mean_test_participant_perfect_share",
        "sd_test_participant_perfect_share",
    ]
    return summary.merge(
        consistency.loc[:, consistency_columns],
        on=["model", "scenario"],
        how="left",
        validate="one_to_one",
    )


def _write_markdown(summary: pd.DataFrame, path: Path) -> None:
    lines = [
        "# Predictive model comparison",
        "",
        (
            "All entries use the same 20 reproducible 85/15 respondent-held-out "
            "splits and direct pairwise choices."
        ),
        "",
        "| Scenario | Model | Train accuracy | Test accuracy | Test log loss | Test Brier | Test ECE-10 |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in summary.to_dict("records"):
        lines.append(
            f"| {row['scenario']} | {row['model']} | "
            f"{row['mean_train_accuracy']:.3f} | "
            f"{row['mean_test_accuracy']:.3f} | "
            f"{row['mean_test_log_loss']:.3f} | "
            f"{row['mean_test_brier_score']:.3f} | "
            f"{row['mean_test_ece_10']:.3f} |"
        )
    lines.extend(
        [
            "",
            (
                "Mixed-logit training metrics condition on shrunk effects for known "
                "training participants; its test metrics integrate over the fitted "
                "random-effect population for entirely new participants."
            ),
            "",
        ]
    )
    path.write_text("\n".join(lines))


def _write_dimension_search(summary: pd.DataFrame, path: Path) -> pd.DataFrame:
    """Write ideal-point k results and their accuracy gaps from conditional BT."""
    ideal = summary[summary["model_family"] == "ideal_point"].copy()
    bt = (
        summary[summary["model"] == "conditional_bt"]
        .set_index("scenario")["mean_test_accuracy"]
        .rename("bt_mean_test_accuracy")
    )
    ideal["latent_dim"] = ideal["latent_dim"].astype(int)
    ideal = ideal.merge(bt, left_on="scenario", right_index=True, how="left")
    ideal["test_accuracy_gap_vs_bt"] = (
        ideal["mean_test_accuracy"] - ideal["bt_mean_test_accuracy"]
    )
    columns = [
        "scenario",
        "latent_dim",
        "mean_train_accuracy",
        "mean_test_accuracy",
        "sd_test_accuracy",
        "mean_test_log_loss",
        "mean_test_brier_score",
        "mean_test_ece_10",
        "bt_mean_test_accuracy",
        "test_accuracy_gap_vs_bt",
    ]
    search = ideal.loc[:, columns].copy()
    overall = (
        search.groupby("latent_dim", as_index=False)
        .agg(
            mean_train_accuracy=("mean_train_accuracy", "mean"),
            mean_test_accuracy=("mean_test_accuracy", "mean"),
            sd_test_accuracy=("sd_test_accuracy", "mean"),
            mean_test_log_loss=("mean_test_log_loss", "mean"),
            mean_test_brier_score=("mean_test_brier_score", "mean"),
            mean_test_ece_10=("mean_test_ece_10", "mean"),
            bt_mean_test_accuracy=("bt_mean_test_accuracy", "mean"),
            test_accuracy_gap_vs_bt=("test_accuracy_gap_vs_bt", "mean"),
        )
    )
    overall.insert(0, "scenario", "average_all_tasks")
    search = pd.concat([search, overall], ignore_index=True)
    search["best_test_accuracy_within_scenario"] = search.groupby("scenario")[
        "mean_test_accuracy"
    ].transform("max").eq(search["mean_test_accuracy"])
    scenario_categories = (*SCENARIO_ORDER, "average_all_tasks")
    search["scenario"] = pd.Categorical(
        search["scenario"], categories=scenario_categories, ordered=True
    )
    search = search.sort_values(["scenario", "latent_dim"]).reset_index(drop=True)
    search["scenario"] = search["scenario"].astype(str)
    search.to_csv(path, index=False)
    return search


def build_registry() -> dict:
    """Build the requested primary predictive-model comparison."""
    frames = [
        _standardize(_large_margin_l1()),
        _standardize(_complex_metrics()),
        _standardize(_protected_l1()),
        _standardize(_attribute_match_count()),
        _standardize(_single_attribute_match()),
        _standardize(_amce_matching_tree()),
        _standardize(_subtracted_profile_bt()),
        _standardize(_conditional_bt()),
    ]
    split_metrics = pd.concat(frames, ignore_index=True)
    available_cells = pd.MultiIndex.from_tuples(
        [
            (model, scenario)
            for scenario, models in SCENARIO_MODEL_ORDER.items()
            for model in models
        ],
        names=["model", "scenario"],
    )
    observed_cells = pd.MultiIndex.from_frame(
        split_metrics[["model", "scenario"]]
    )
    split_metrics = split_metrics[observed_cells.isin(available_cells)].copy()
    _validate_splits(split_metrics)
    _validate_participant_disjointness(split_metrics)
    split_metrics["model"] = pd.Categorical(
        split_metrics["model"], categories=MODEL_ORDER, ordered=True
    )
    split_metrics["scenario"] = pd.Categorical(
        split_metrics["scenario"], categories=SCENARIO_ORDER, ordered=True
    )
    split_metrics = split_metrics.sort_values(
        ["scenario", "model", "split"]
    ).reset_index(drop=True)
    split_metrics["model"] = split_metrics["model"].astype(str)
    split_metrics["scenario"] = split_metrics["scenario"].astype(str)
    summary = _merge_participant_consistency(_summarize(split_metrics))
    split_path = HERE / "predictive_model_split_metrics.csv"
    summary_path = HERE / "predictive_models.csv"
    split_metrics.to_csv(split_path, index=False)
    summary.to_csv(summary_path, index=False)
    _write_markdown(summary, HERE / "PREDICTIVE_MODELS.md")
    dimension_search_path = HERE / "ideal_point" / "dimension_search.csv"
    dimension_search = pd.read_csv(dimension_search_path)
    metadata = {
        "models": list(MODEL_ORDER),
        "scenarios": list(SCENARIO_ORDER),
        "models_by_scenario": {
            scenario: list(models)
            for scenario, models in SCENARIO_MODEL_ORDER.items()
        },
        "splits": 20,
        "test_fraction": 0.15,
        "split_unit": "respondent",
        "participant_disjointness_audit": {
            "scenario_splits_checked": len(SCENARIO_ORDER) * 20,
            "overlapping_splits": 0,
        },
        "task_scope": "direct",
        "seed": 20260719,
        "excluded_from_primary_comparison": [
            "ideal_point_k2_through_k10",
            "mixed_logit",
            "conditional_bt_full",
            "conditional_bt_full_tuned",
        ],
        "summary": str(summary_path.relative_to(ANALYSIS_DIR)),
        "split_metrics": str(split_path.relative_to(ANALYSIS_DIR)),
        "ideal_point_dimension_search": str(
            dimension_search_path.relative_to(ANALYSIS_DIR)
        ),
        "participant_consistency": {
            "models": ["weighted_l1", "conditional_bt"],
            "summary": str(
                (
                    HERE
                    / "participant_consistency"
                    / "results"
                    / "summary.csv"
                ).relative_to(ANALYSIS_DIR)
            ),
            "strict_tie_rule": (
                "Exact score ties count as inconsistent, matching the "
                "supplementary definition"
            ),
        },
    }
    (HERE / "predictive_models_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    return {
        "summary_path": str(summary_path),
        "split_metrics_path": str(split_path),
        "dimension_search_path": str(dimension_search_path),
        "rows": len(summary),
        "dimension_search_rows": len(dimension_search),
    }


if __name__ == "__main__":
    print(json.dumps(build_registry(), indent=2))
