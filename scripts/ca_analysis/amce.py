"""Estimate mismatch AMCEs with respondent-level inference."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from .config import CONDITIONS, DATA_DIR, FIGURES_DIR, TABLES_DIR, ensure_output_dirs


def candidate_rows(comparisons: pd.DataFrame, condition: str) -> pd.DataFrame:
    """Turn each direct choice into two candidate rows with mismatch indicators."""
    attributes = CONDITIONS[condition]["attributes"]
    source = comparisons[
        (comparisons["condition"] == condition) & (comparisons["task_type"] == "pairwise")
    ].copy()
    rows = []
    for side in (1, 2):
        out = pd.DataFrame({
            "condition": condition,
            "respondent_id": source["respondent_id"],
            "task_index": source["task_index"],
            "chosen": (source["chosen_side"] == side).astype(float),
        })
        for attribute in attributes:
            respondent = source[f"respondent_{attribute}"].replace("", np.nan)
            candidate = source[f"candidate{side}_{attribute}"].replace("", np.nan)
            out[f"mismatch_{attribute}"] = np.where(
                respondent.isna() | candidate.isna(), np.nan,
                (respondent != candidate).astype(float),
            )
            out[f"respondent_{attribute}"] = respondent
        rows.append(out)
    return pd.concat(rows, ignore_index=True)


def respondent_amce(candidate_df: pd.DataFrame, condition: str) -> pd.DataFrame:
    results = []
    for attribute in CONDITIONS[condition]["attributes"]:
        column = f"mismatch_{attribute}"
        valid = candidate_df.dropna(subset=[column])
        different = valid[valid[column] == 1].groupby("respondent_id")["chosen"].mean()
        same = valid[valid[column] == 0].groupby("respondent_id")["chosen"].mean()
        effects = different.to_frame("different").join(same.to_frame("same"), how="inner")
        values = effects["different"] - effects["same"]
        n = len(values)
        estimate = float(values.mean()) if n else np.nan
        se = float(values.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan
        critical = float(stats.t.ppf(0.975, n - 1)) if n > 1 else np.nan
        results.append({
            "condition": condition,
            "attribute": attribute,
            "estimate": estimate,
            "standard_error": se,
            "ci_low": estimate - critical * se if n > 1 else np.nan,
            "ci_high": estimate + critical * se if n > 1 else np.nan,
            "respondents_with_both_states": n,
            "candidate_rows_mismatch": int((valid[column] == 1).sum()),
            "candidate_rows_match": int((valid[column] == 0).sum()),
            "condition_respondents": int(candidate_df["respondent_id"].nunique()),
            "condition_pairwise_choices": int(len(candidate_df) // 2),
            "method": "respondent_mean_difference",
        })
    return pd.DataFrame(results)


def adjusted_joint_model(candidate_df: pd.DataFrame, condition: str) -> pd.DataFrame:
    """Joint LPM with a respondent-clustered sandwich covariance estimator."""
    attributes = CONDITIONS[condition]["attributes"]
    columns = [f"mismatch_{attribute}" for attribute in attributes]
    data = candidate_df.dropna(subset=columns + ["chosen"]).copy()
    x = np.column_stack([np.ones(len(data)), data[columns].to_numpy(float)])
    y = data["chosen"].to_numpy(float)
    bread = np.linalg.pinv(x.T @ x)
    # Accelerate BLAS on some macOS/Numpy combinations can leave floating-point
    # status flags set after SVD and emit spurious matmul warnings. Inputs and
    # outputs are checked below; local errstate keeps logs readable.
    with np.errstate(all="ignore"):
        beta = bread @ x.T @ y
        residual = y - x @ beta
    if not np.isfinite(beta).all() or not np.isfinite(residual).all():
        raise FloatingPointError("Non-finite values in adjusted AMCE fit")
    meat = np.zeros((x.shape[1], x.shape[1]))
    groups = data["respondent_id"].astype(str).to_numpy()
    unique_groups = np.unique(groups)
    for group in unique_groups:
        mask = groups == group
        score = x[mask].T @ residual[mask]
        meat += np.outer(score, score)
    n, k, g = len(data), x.shape[1], len(unique_groups)
    correction = (g / (g - 1)) * ((n - 1) / (n - k)) if g > 1 and n > k else 1
    covariance = correction * bread @ meat @ bread
    standard_errors = np.sqrt(np.clip(np.diag(covariance), 0, None))
    critical = float(stats.t.ppf(0.975, g - 1)) if g > 1 else 1.96
    rows = []
    for index, attribute in enumerate(attributes, start=1):
        rows.append({
            "condition": condition,
            "attribute": attribute,
            "estimate": beta[index],
            "standard_error": standard_errors[index],
            "ci_low": beta[index] - critical * standard_errors[index],
            "ci_high": beta[index] + critical * standard_errors[index],
            "respondents": g,
            "candidate_rows": n,
            "method": "joint_lpm_clustered_by_respondent",
        })
    return pd.DataFrame(rows)


def joint_attribute_contrast(
    candidate_df: pd.DataFrame, condition: str, first: str, second: str,
) -> pd.DataFrame:
    """Test a difference between two mismatch coefficients in the joint LPM.

    The covariance is clustered by respondent, matching ``adjusted_joint_model``.
    A negative estimate means the first attribute has the more negative mismatch
    effect.
    """
    attributes = list(CONDITIONS[condition]["attributes"])
    if first not in attributes or second not in attributes:
        raise ValueError("Both contrast attributes must be visible in the condition")
    columns = [f"mismatch_{attribute}" for attribute in attributes]
    data = candidate_df.dropna(subset=columns + ["chosen"]).copy()
    x = np.column_stack([np.ones(len(data)), data[columns].to_numpy(float)])
    y = data["chosen"].to_numpy(float)
    bread = np.linalg.pinv(x.T @ x)
    with np.errstate(all="ignore"):
        beta = bread @ x.T @ y
        residual = y - x @ beta
    groups = data["respondent_id"].astype(str).to_numpy()
    unique_groups = np.unique(groups)
    meat = np.zeros((x.shape[1], x.shape[1]))
    for group in unique_groups:
        mask = groups == group
        score = x[mask].T @ residual[mask]
        meat += np.outer(score, score)
    n, k, g = len(data), x.shape[1], len(unique_groups)
    correction = (g / (g - 1)) * ((n - 1) / (n - k)) if g > 1 and n > k else 1
    covariance = correction * bread @ meat @ bread
    contrast = np.zeros(x.shape[1])
    contrast[1 + attributes.index(first)] = 1
    contrast[1 + attributes.index(second)] = -1
    estimate = float(contrast @ beta)
    standard_error = float(np.sqrt(max(contrast @ covariance @ contrast, 0)))
    degrees_freedom = g - 1
    critical = float(stats.t.ppf(0.975, degrees_freedom))
    t_statistic = estimate / standard_error if standard_error > 0 else np.nan
    p_value = float(2 * stats.t.sf(abs(t_statistic), degrees_freedom))
    return pd.DataFrame([{
        "condition": condition,
        "contrast": f"{first}_minus_{second}",
        "estimate": estimate,
        "standard_error": standard_error,
        "ci_low": estimate - critical * standard_error,
        "ci_high": estimate + critical * standard_error,
        "t_statistic": t_statistic,
        "degrees_freedom": degrees_freedom,
        "two_sided_p_value": p_value,
        "respondents": g,
        "candidate_rows": n,
        "method": "joint_lpm_contrast_clustered_by_respondent",
    }])


def heterogeneity(candidate_df: pd.DataFrame, condition: str) -> pd.DataFrame:
    rows = []
    for segment in ("gender", "age_group"):
        segment_col = f"respondent_{segment}"
        if segment_col not in candidate_df:
            continue
        for value, group in candidate_df.groupby(segment_col, dropna=True):
            estimates = respondent_amce(group, condition)
            estimates = estimates[estimates["respondents_with_both_states"] >= 20].copy()
            if estimates.empty:
                continue
            estimates["segment_attribute"] = segment
            estimates["segment_value"] = value
            rows.append(estimates)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def _correlation_diagnostics(candidate_df: pd.DataFrame, condition: str) -> pd.DataFrame:
    columns = [f"mismatch_{attribute}" for attribute in CONDITIONS[condition]["attributes"]]
    matrix = candidate_df[columns].corr()
    matrix.index = [value.removeprefix("mismatch_") for value in matrix.index]
    matrix.columns = [value.removeprefix("mismatch_") for value in matrix.columns]
    return matrix


def plot_amce(results: pd.DataFrame) -> None:
    conditions = list(CONDITIONS)
    fig, axes = plt.subplots(1, len(conditions), figsize=(16, 4.4), sharex=True)
    for ax, condition in zip(axes, conditions):
        part = results[results["condition"] == condition].sort_values("estimate")
        y = np.arange(len(part))
        ax.errorbar(
            part["estimate"], y,
            xerr=np.vstack([part["estimate"] - part["ci_low"], part["ci_high"] - part["estimate"]]),
            fmt="o", markersize=6.5, capsize=3.5, elinewidth=1.6,
            color="#2369a2", ecolor="#8ab6d6",
        )
        ax.axvline(0, color="#555555", linewidth=1.4)
        labels = [attribute.replace("_", " ") for attribute in part["attribute"]]
        ax.set_yticks(y, labels, fontsize=12)
        respondent_counts = part["condition_respondents"].unique()
        if len(respondent_counts) != 1:
            raise RuntimeError(
                f"Inconsistent respondent counts in AMCE results for {condition}: "
                f"{respondent_counts.tolist()}"
            )
        respondents = int(respondent_counts[0])
        ax.set_title(
            f"{CONDITIONS[condition]['label']}\n"
            f"N={respondents:,}",
            fontsize=13,
            pad=5,
        )
        ax.tick_params(axis="x", labelsize=12)
        ax.grid(axis="x", alpha=0.2)
    fig.supxlabel(
        "Mismatch AMCE (different minus same)",
        fontsize=13.5,
        y=0.01,
    )
    fig.suptitle(
        "Which attributes shape perceived representation?",
        fontsize=16.5,
        fontweight="bold",
        y=0.99,
    )
    fig.tight_layout(rect=(0, 0.09, 1, 0.90), w_pad=4.5)
    fig.subplots_adjust(top=0.75, bottom=0.20)
    fig.savefig(FIGURES_DIR / "amce_by_condition.png", dpi=200)
    plt.close(fig)


def run(dataset: str = "all") -> dict[str, int]:
    ensure_output_dirs()
    comparisons = pd.read_csv(DATA_DIR / "comparisons.csv", keep_default_na=False)
    selected = {
        "all": list(CONDITIONS),
        "independent": ["general_with_party", "climate_without_party"],
        "correlated": ["climate_with_party"],
    }[dataset]
    primary_parts = []
    heterogeneity_parts = []
    candidate_counts = {}
    for condition in selected:
        candidates = candidate_rows(comparisons, condition)
        candidate_counts[condition] = len(candidates)
        primary_parts.append(respondent_amce(candidates, condition))
        heterogeneous = heterogeneity(candidates, condition)
        if not heterogeneous.empty:
            heterogeneity_parts.append(heterogeneous)
        _correlation_diagnostics(candidates, condition).to_csv(
            TABLES_DIR / f"amce_mismatch_correlations_{condition}.csv"
        )
        candidates.to_csv(TABLES_DIR / f"amce_candidate_rows_{condition}.csv", index=False)

    primary = pd.concat(primary_parts, ignore_index=True)
    suffix = "all" if dataset == "all" else dataset
    primary.to_csv(TABLES_DIR / f"amce_primary_{suffix}.csv", index=False)
    if heterogeneity_parts:
        pd.concat(heterogeneity_parts, ignore_index=True).to_csv(
            TABLES_DIR / f"amce_heterogeneity_{suffix}.csv", index=False
        )
    if "climate_with_party" in selected:
        joint_candidates = candidate_rows(comparisons, "climate_with_party")
        adjusted_joint_model(joint_candidates, "climate_with_party").to_csv(
            TABLES_DIR / "amce_joint_adjusted.csv", index=False
        )
        joint_attribute_contrast(
            joint_candidates, "climate_with_party",
            "political_alignment", "climate_concern",
        ).to_csv(TABLES_DIR / "amce_joint_party_concern_contrast.csv", index=False)
    if dataset == "all":
        plot_amce(primary)
    summary = {"candidate_rows": candidate_counts, "primary_estimates": len(primary)}
    (TABLES_DIR / f"amce_run_summary_{suffix}.json").write_text(json.dumps(summary, indent=2) + "\n")
    return {"primary_estimates": len(primary), **candidate_counts}
