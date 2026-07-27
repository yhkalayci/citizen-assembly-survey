#!/usr/bin/env python3
"""Compare marginal-quota panels with learned-metric Fair Greedy Capture.

The experiment uses the filtered ``climate_with_party`` pool, draws 250
panels of size 40 under each method, and evaluates nine individual attributes
and twelve joint attribute distributions using total variation (TV) distance
from the pool.

For each metric panel, ``n mod 40`` people are first excluded uniformly so the
remaining pool divides into 40 equal groups. Balls expand among active people;
when a ball first captures one group, one captured person is selected uniformly
and the whole ball is removed. This is the Fair Greedy Capture selection step.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path

os.environ.setdefault(
    "MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "citizens-assemblies-matplotlib")
)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch


ANALYSIS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from ca_analysis.config import CONDITIONS, DATA_DIR, ORDERS  # noqa: E402
from ca_analysis.flanigan_leximin import (  # noqa: E402
    IMPLEMENTATION_COMMIT,
    IMPLEMENTATION_PATH,
    IMPLEMENTATION_SHA256,
    _audit_distribution,
    _load_replication,
    _solver_inputs,
)
from ca_analysis.structural import build_choice_data, fit_weighted  # noqa: E402


SEED = 20260722
CONDITION = "climate_with_party"
PANEL_SIZE = 40
REPETITIONS = 250
EXPECTED_POOL_SIZE = 576

# These sets prioritize the largest learned weights and the cues central to the
# paper. Region operationalizes the user's requested location intersections.
# The final set jointly evaluates the four highest-weight attributes.
ATTRIBUTE_SETS: tuple[tuple[str, ...], ...] = (
    ("climate_concern",),
    ("political_alignment",),
    ("age_group",),
    ("education_level",),
    ("region",),
    ("ethnicity",),
    ("gender",),
    ("disability_status",),
    ("area_type",),
    ("political_alignment", "climate_concern"),
    ("political_alignment", "region"),
    ("political_alignment", "age_group"),
    ("political_alignment", "education_level"),
    ("climate_concern", "region"),
    ("climate_concern", "age_group"),
    ("climate_concern", "education_level"),
    ("political_alignment", "region", "climate_concern"),
    ("political_alignment", "age_group", "climate_concern"),
    ("political_alignment", "region", "age_group"),
    ("political_alignment", "climate_concern", "age_group", "education_level"),
    (
        "political_alignment", "climate_concern", "age_group",
        "education_level", "region",
    ),
)

# Backward-compatible name for code that imported the earlier joint-only list.
INTERSECTIONS = ATTRIBUTE_SETS

DISPLAY_NAMES = {
    "political_alignment": "Party",
    "climate_concern": "Concern",
    "region": "Region",
    "age_group": "Age",
    "education_level": "Education",
    "ethnicity": "Ethnicity",
    "gender": "Gender",
    "disability_status": "Disability",
    "area_type": "Area type",
}


def intersection_name(features: tuple[str, ...]) -> str:
    return " × ".join(DISPLAY_NAMES.get(feature, feature) for feature in features)


def load_pool() -> pd.DataFrame:
    """Load the complete second-survey participant pool in stable ID order."""
    features = list(CONDITIONS[CONDITION]["attributes"])
    frame = pd.read_csv(DATA_DIR / "participants.csv", keep_default_na=False)
    frame = frame[frame["condition"].eq(CONDITION)].copy()
    if len(frame) != EXPECTED_POOL_SIZE:
        raise RuntimeError(
            f"Expected {EXPECTED_POOL_SIZE} filtered second-survey participants, "
            f"found {len(frame)}"
        )
    if (frame[["respondent_id", *features]] == "").any().any():
        raise RuntimeError("Second-survey pool contains missing selection attributes")
    if frame["respondent_id"].duplicated().any():
        raise RuntimeError("Second-survey participant IDs are not unique")
    return frame.sort_values("respondent_id").reset_index(drop=True)


def fit_full_direct_choice_metric() -> tuple[list[str], np.ndarray, np.ndarray]:
    """Fit the paper's nonnegative weighted L1 distance to all direct choices."""
    features = list(CONDITIONS[CONDITION]["attributes"])
    comparisons = pd.read_csv(DATA_DIR / "comparisons.csv", keep_default_na=False)
    data = build_choice_data(comparisons, CONDITION, features)
    direct = data.task_types == "pairwise"
    if not direct.all():
        raise RuntimeError("The second survey unexpectedly contains non-pairwise rows")
    raw_weights = fit_weighted(data, direct)
    if not np.isfinite(raw_weights).all() or (raw_weights < 0).any():
        raise RuntimeError("Learned metric weights are invalid")
    total = float(raw_weights.sum())
    if total <= 0:
        raise RuntimeError("Learned metric has zero total weight")
    return features, raw_weights, raw_weights / total


def participant_distance_matrix(
    pool: pd.DataFrame, features: list[str], weights: np.ndarray,
) -> np.ndarray:
    """Construct the symmetric weighted-L1 matrix used by Greedy Capture."""
    n = len(pool)
    output = np.zeros((n, n), dtype=float)
    for feature, weight in zip(features, weights):
        if feature in ORDERS:
            mapping = {value: index for index, value in enumerate(ORDERS[feature])}
            codes = pool[feature].map(mapping)
            if codes.isna().any():
                missing = sorted(pool.loc[codes.isna(), feature].unique())
                raise RuntimeError(f"Unordered values for {feature}: {missing}")
            values = codes.to_numpy(float)
            component = np.abs(values[:, None] - values[None, :]) / max(len(mapping) - 1, 1)
        else:
            values = pool[feature].to_numpy(str)
            component = (values[:, None] != values[None, :]).astype(float)
        output += float(weight) * component
    if not np.allclose(output, output.T) or not np.allclose(np.diag(output), 0):
        raise RuntimeError("Participant distance matrix is not a valid symmetric dissimilarity")
    return output


def fair_greedy_capture_panel(
    distances: np.ndarray,
    respondent_ids: np.ndarray,
    panel_size: int,
    rng: np.random.Generator,
) -> tuple[list[str], list[dict], list[str]]:
    """Apply Fair Greedy Capture after uniformly trimming for divisibility.

    ``n % panel_size`` people are excluded uniformly at random. The remaining
    pool is divisible into equal capture groups. At each round, balls expand
    until some active center contains one full group; ties among simultaneous
    centers and boundary members are random. One member of the captured group
    is then selected uniformly as its representative.
    """
    n = len(respondent_ids)
    if distances.shape != (n, n):
        raise ValueError("Distance matrix and respondent IDs are misaligned")
    excluded_count = n % panel_size
    excluded = (
        rng.choice(n, size=excluded_count, replace=False)
        if excluded_count else np.array([], dtype=int)
    )
    eligible_pool_size = n - excluded_count
    capture_size = eligible_pool_size // panel_size
    if capture_size < 1:
        raise ValueError("Panel size cannot exceed pool size")
    active = np.ones(n, dtype=bool)
    active[excluded] = False
    panel: list[str] = []
    diagnostics: list[dict] = []

    for round_index in range(panel_size):
        active_indices = np.flatnonzero(active)
        if len(active_indices) < capture_size:
            raise RuntimeError("Insufficient active participants for another capture")
        active_distances = distances[np.ix_(active_indices, active_indices)]
        radii = np.partition(active_distances, capture_size - 1, axis=1)[:, capture_size - 1]
        minimum_radius = float(radii.min())
        eligible = active_indices[np.isclose(radii, minimum_radius, rtol=0, atol=1e-12)]
        center = int(rng.choice(eligible))

        # Always include the ball center. Fill the rest with the closest active
        # people, using fresh random priorities only for exact boundary ties.
        others = active_indices[active_indices != center]
        priorities = rng.random(len(others))
        order = np.lexsort((priorities, distances[center, others]))
        captured = np.concatenate(([center], others[order[: capture_size - 1]]))
        realized_radius = float(distances[center, captured].max())
        if realized_radius > minimum_radius + 1e-12:
            raise RuntimeError("Captured ball exceeds the first eligible radius")
        if not active[captured].all() or len(np.unique(captured)) != capture_size:
            raise RuntimeError("Greedy Capture selected an invalid active ball")

        representative = int(rng.choice(captured))
        panel.append(str(respondent_ids[representative]))
        diagnostics.append({
            "round": round_index + 1,
            "center_id": str(respondent_ids[center]),
            "representative_id": str(respondent_ids[representative]),
            "representative_is_center": bool(representative == center),
            "captured_member_ids": "|".join(str(respondent_ids[index]) for index in captured),
            "active_before": int(active.sum()),
            "capture_size": int(capture_size),
            "capture_radius": realized_radius,
            "eligible_centers_at_radius": int(len(eligible)),
        })
        active[captured] = False

    if len(panel) != panel_size or len(set(panel)) != panel_size:
        raise RuntimeError("Fair Greedy Capture did not return a unique exact-size panel")
    if active.any():
        raise RuntimeError("Eligible people remain after equal-size captures")
    excluded_ids = [str(value) for value in respondent_ids[excluded]]
    return panel, diagnostics, excluded_ids


def sample_metric_panels(
    pool: pd.DataFrame,
    distances: np.ndarray,
    panel_size: int,
    repetitions: int,
    seed: int,
) -> tuple[list[list[str]], pd.DataFrame, pd.DataFrame]:
    """Generate independently randomized Fair Greedy Capture panels."""
    respondent_ids = pool["respondent_id"].to_numpy(str)
    rng = np.random.default_rng(seed)
    panels: list[list[str]] = []
    diagnostic_rows: list[dict] = []
    exclusion_rows: list[dict] = []
    for repetition in range(repetitions):
        panel, diagnostics, excluded = fair_greedy_capture_panel(
            distances, respondent_ids, panel_size, rng
        )
        panels.append(panel)
        diagnostic_rows.extend({"repetition": repetition, **row} for row in diagnostics)
        exclusion_rows.extend(
            {
                "repetition": repetition,
                "respondent_id": person_id,
                "status": "uniformly_excluded_before_capture",
            }
            for person_id in excluded
        )
    return panels, pd.DataFrame(diagnostic_rows), pd.DataFrame(exclusion_rows)


def sample_leximin_quota_panels(
    pool: pd.DataFrame,
    features: list[str],
    panel_size: int,
    repetitions: int,
    seed: int,
) -> tuple[list[list[str]], dict, dict]:
    """Draw panels from released LEXIMIN under all one-way marginal quotas."""
    records = pool[["respondent_id", *features]].to_dict("records")
    targets, categories, people, columns = _solver_inputs(records, features, panel_size)
    replication = _load_replication()
    console = io.StringIO()
    with contextlib.redirect_stdout(console):
        committees, probabilities, output_lines = replication.find_distribution_leximin(
            categories, people, columns, panel_size, False, []
        )
    ordered = sorted(zip(committees, probabilities), key=lambda item: tuple(sorted(item[0])))
    committees = [list(committee) for committee, _ in ordered]
    probabilities = np.asarray([probability for _, probability in ordered], dtype=float)
    audit = _audit_distribution(committees, probabilities, people, categories, panel_size)
    rng = np.random.default_rng(seed)
    sampled = rng.choice(len(committees), size=repetitions, p=probabilities)
    panels = [committees[index] for index in sampled]
    metadata = {
        "algorithm": "released LEXIMIN distribution",
        "features": features,
        "quota_definition": "Hamilton one-way marginal target with target +/- 1 seat bounds",
        "supported_committees": len(committees),
        "implementation_path": str(IMPLEMENTATION_PATH),
        "implementation_commit": IMPLEMENTATION_COMMIT,
        "implementation_sha256": IMPLEMENTATION_SHA256,
        "solver_backend": "SciPy/HiGHS compatibility facade",
        "distribution_audit": audit,
        "solver_output_tail": output_lines[-20:],
        "console_output_tail": console.getvalue().splitlines()[-20:],
    }
    return panels, targets, metadata


def panels_to_long(method: str, panels: list[list[str]]) -> pd.DataFrame:
    rows = []
    for repetition, panel in enumerate(panels):
        if len(panel) != len(set(panel)):
            raise RuntimeError(f"{method} panel {repetition} contains duplicate members")
        rows.extend({
            "method": method,
            "repetition": repetition,
            "seat": seat,
            "respondent_id": respondent_id,
        } for seat, respondent_id in enumerate(panel, start=1))
    return pd.DataFrame(rows)


def audit_quota_panels(
    pool: pd.DataFrame,
    panels: list[list[str]],
    targets: dict,
    tolerance: int = 1,
) -> int:
    by_id = pool.set_index("respondent_id")
    maximum_violation = 0
    for panel in panels:
        selected = by_id.loc[panel]
        for feature, feature_targets in targets.items():
            counts = selected[feature].value_counts()
            for value, target in feature_targets.items():
                deviation = abs(int(counts.get(value, 0)) - int(target))
                maximum_violation = max(maximum_violation, max(0, deviation - tolerance))
    if maximum_violation:
        raise RuntimeError(f"Sampled quota panels violate bounds by {maximum_violation} seats")
    return maximum_violation


def joint_distribution(frame: pd.DataFrame, features: tuple[str, ...]) -> pd.Series:
    return frame.groupby(list(features), dropna=False).size() / len(frame)


def compute_tv_results(
    pool: pd.DataFrame,
    panels_by_method: dict[str, list[list[str]]],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute panel-to-pool TV over each observed joint distribution."""
    by_id = pool.set_index("respondent_id", drop=False)
    definition_rows = []
    tv_rows = []
    for index, features in enumerate(ATTRIBUTE_SETS, start=1):
        name = intersection_name(features)
        set_type = "individual" if len(features) == 1 else f"{len(features)}-way joint"
        pool_distribution = joint_distribution(pool, features)
        definition_rows.append({
            "intersection_id": index,
            "intersection": name,
            "features": "|".join(features),
            "dimensions": len(features),
            "set_type": set_type,
            "observed_joint_cells": int(len(pool_distribution)),
            "theoretical_joint_cells": int(np.prod([pool[feature].nunique() for feature in features])),
        })
        for method, panels in panels_by_method.items():
            for repetition, panel in enumerate(panels):
                selected = by_id.loc[panel]
                panel_distribution = joint_distribution(selected, features)
                aligned = panel_distribution.reindex(pool_distribution.index, fill_value=0.0)
                tv = 0.5 * float(np.abs(aligned - pool_distribution).sum())
                tv_rows.append({
                    "method": method,
                    "repetition": repetition,
                    "intersection_id": index,
                    "intersection": name,
                    "features": "|".join(features),
                    "dimensions": len(features),
                    "set_type": set_type,
                    "total_variation": tv,
                })
    return pd.DataFrame(tv_rows), pd.DataFrame(definition_rows)


def summarize_tv(
    values: pd.DataFrame, seed: int, bootstrap_draws: int = 10_000,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    summary = values.groupby(
        ["intersection_id", "intersection", "dimensions", "set_type", "method"],
        sort=False,
    ).agg(
        mean_tv=("total_variation", "mean"),
        sd_tv=("total_variation", "std"),
        median_tv=("total_variation", "median"),
        p05_tv=("total_variation", lambda x: x.quantile(0.05)),
        p95_tv=("total_variation", lambda x: x.quantile(0.95)),
        minimum_tv=("total_variation", "min"),
        maximum_tv=("total_variation", "max"),
        panels=("repetition", "count"),
    ).reset_index()

    rng = np.random.default_rng(seed)
    comparison_rows = []
    for (intersection_id, name), group in values.groupby(
        ["intersection_id", "intersection"], sort=False
    ):
        quota = group.loc[group["method"].eq("quota_leximin"), "total_variation"].to_numpy()
        metric = group.loc[
            group["method"].eq("metric_fair_greedy_capture"), "total_variation"
        ].to_numpy()
        if len(quota) == 0 or len(metric) == 0:
            raise RuntimeError("A method is missing from the TV comparison")
        draws = (
            metric[rng.integers(0, len(metric), size=(bootstrap_draws, len(metric)))].mean(axis=1)
            - quota[rng.integers(0, len(quota), size=(bootstrap_draws, len(quota)))].mean(axis=1)
        )
        comparison_rows.append({
            "intersection_id": int(intersection_id),
            "intersection": name,
            "dimensions": int(group["dimensions"].iloc[0]),
            "set_type": str(group["set_type"].iloc[0]),
            "metric_mean_tv": float(metric.mean()),
            "quota_mean_tv": float(quota.mean()),
            "mean_difference_metric_minus_quota": float(metric.mean() - quota.mean()),
            "bootstrap_ci_low": float(np.quantile(draws, 0.025)),
            "bootstrap_ci_high": float(np.quantile(draws, 0.975)),
            "metric_better_fraction_all_cross_method_pairs": float(
                (metric[:, None] < quota[None, :]).mean()
            ),
            "metric_equal_fraction_all_cross_method_pairs": float(
                np.isclose(metric[:, None], quota[None, :], atol=1e-12).mean()
            ),
            "bootstrap_draws": bootstrap_draws,
            "interval_interpretation": "Monte Carlo panel-generation uncertainty, not population inference",
        })
    return summary, pd.DataFrame(comparison_rows)


def plot_distributions(
    values: pd.DataFrame, output: Path, pool_size: int = EXPECTED_POOL_SIZE,
) -> None:
    names = [intersection_name(features) for features in ATTRIBUTE_SETS]
    quota = [
        values[(values["intersection"].eq(name)) & values["method"].eq("quota_leximin")][
            "total_variation"
        ].to_numpy()
        for name in names
    ]
    metric = [
        values[
            (values["intersection"].eq(name))
            & values["method"].eq("metric_fair_greedy_capture")
        ][
            "total_variation"
        ].to_numpy()
        for name in names
    ]
    positions = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(10.6, max(7.2, 0.65 * len(names) + 1.5)))
    first = ax.violinplot(
        quota, positions=positions - 0.17, widths=0.30, vert=False,
        showmeans=False, showmedians=True, showextrema=False,
    )
    second = ax.violinplot(
        metric, positions=positions + 0.17, widths=0.30, vert=False,
        showmeans=False, showmedians=True, showextrema=False,
    )
    for body in first["bodies"]:
        body.set_facecolor("#5b8db8")
        body.set_edgecolor("#17324d")
        body.set_linewidth(0.8)
        body.set_alpha(0.78)
    for body in second["bodies"]:
        body.set_facecolor("#e08b4b")
        body.set_edgecolor("#5d2504")
        body.set_linewidth(0.8)
        body.set_alpha(0.78)
    first["cmedians"].set_color("#17324d")
    first["cmedians"].set_linewidth(1.5)
    second["cmedians"].set_color("#5d2504")
    second["cmedians"].set_linewidth(1.5)
    ax.set_yticks(positions)
    ax.set_yticklabels(names)
    ax.invert_yaxis()
    ax.set_xlabel(f"Total variation from the {pool_size}-person pool")
    ax.set_title(
        "Attribute-distribution error across selection methods\n"
        "N = 250 panels per method; panel size = 40"
    )
    ax.grid(axis="x", alpha=0.2)
    ax.legend(
        [
            Patch(facecolor="#5b8db8", edgecolor="#17324d", alpha=0.78),
            Patch(facecolor="#e08b4b", edgecolor="#5d2504", alpha=0.78),
        ],
        ["Marginal quotas (LEXIMIN)", "Learned-metric Fair Greedy Capture"],
        loc="upper right", frameon=False,
    )
    fig.tight_layout()
    fig.savefig(output, dpi=220, bbox_inches="tight")
    plt.close(fig)


def plot_boxplot_distributions(
    values: pd.DataFrame, output: Path, pool_size: int = EXPECTED_POOL_SIZE,
) -> None:
    """Render the original paired box-and-whisker comparison."""
    names = [intersection_name(features) for features in ATTRIBUTE_SETS]
    quota = [
        values[(values["intersection"].eq(name)) & values["method"].eq("quota_leximin")][
            "total_variation"
        ].to_numpy()
        for name in names
    ]
    metric = [
        values[
            (values["intersection"].eq(name))
            & values["method"].eq("metric_fair_greedy_capture")
        ][
            "total_variation"
        ].to_numpy()
        for name in names
    ]
    positions = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(10.6, max(7.2, 0.65 * len(names) + 1.5)))
    first = ax.boxplot(
        quota, positions=positions - 0.17, widths=0.28, vert=False,
        patch_artist=True, showfliers=False,
        medianprops={"color": "#17324d", "linewidth": 1.3},
    )
    second = ax.boxplot(
        metric, positions=positions + 0.17, widths=0.28, vert=False,
        patch_artist=True, showfliers=False,
        medianprops={"color": "#5d2504", "linewidth": 1.3},
    )
    for patch in first["boxes"]:
        patch.set_facecolor("#5b8db8")
        patch.set_alpha(0.82)
    for patch in second["boxes"]:
        patch.set_facecolor("#e08b4b")
        patch.set_alpha(0.82)
    ax.set_yticks(positions)
    ax.set_yticklabels(names)
    ax.invert_yaxis()
    ax.set_xlabel(f"Total variation from the {pool_size}-person pool")
    ax.set_title(
        "Attribute-distribution error across selection methods\n"
        "N = 250 panels per method; panel size = 40"
    )
    ax.grid(axis="x", alpha=0.2)
    ax.legend(
        [first["boxes"][0], second["boxes"][0]],
        ["Marginal quotas (LEXIMIN)", "Learned-metric Fair Greedy Capture"],
        loc="upper right", frameon=False,
    )
    fig.tight_layout()
    fig.savefig(output, dpi=220, bbox_inches="tight")
    plt.close(fig)


def plot_differences(comparison: pd.DataFrame, output: Path) -> None:
    ordered = comparison.sort_values("intersection_id")
    y = np.arange(len(ordered))
    difference = ordered["mean_difference_metric_minus_quota"].to_numpy()
    lower = ordered["bootstrap_ci_low"].to_numpy()
    upper = ordered["bootstrap_ci_high"].to_numpy()
    fig, ax = plt.subplots(figsize=(9.2, max(6.4, 0.55 * len(ordered) + 1.4)))
    colors = np.where(difference < 0, "#2d7f5e", "#a4493d")
    for index, color in enumerate(colors):
        ax.errorbar(
            difference[index], y[index],
            xerr=np.array([[
                difference[index] - lower[index], upper[index] - difference[index]
            ]]).T,
            fmt="none", ecolor=color, elinewidth=1.5, capsize=3,
        )
    ax.scatter(difference, y, c=colors, s=38, zorder=3)
    ax.axvline(0, color="black", linewidth=1, linestyle="--")
    ax.set_yticks(y)
    ax.set_yticklabels(ordered["intersection"])
    ax.invert_yaxis()
    ax.set_xlabel("Mean TV difference: metric Fair Greedy Capture − marginal quotas")
    ax.set_title("Negative values favor metric Fair Greedy Capture")
    ax.grid(axis="x", alpha=0.2)
    fig.tight_layout()
    fig.savefig(output, dpi=220, bbox_inches="tight")
    plt.close(fig)


def write_results_markdown(
    output: Path,
    definitions: pd.DataFrame,
    comparison: pd.DataFrame,
    weights: pd.DataFrame,
    quota_metadata: dict,
    repetitions: int,
    panel_size: int,
    pool_size: int,
    excluded_count: int,
) -> None:
    ranked = comparison.sort_values("mean_difference_metric_minus_quota")
    lines = [
        "# Attribute-set panel comparison",
        "",
        f"This analysis draws **{repetitions} panels of size {panel_size}** from the "
        f"{pool_size}-person filtered second-survey pool under two selection methods. "
        "It measures how "
        "closely each selected panel reproduces nine individual-attribute and "
        "twelve joint distributions using total variation (TV) distance.",
        "",
        "## Methods",
        "",
        "**Marginal-quota baseline.** Panels are sampled from the released LEXIMIN "
        "distribution after imposing separate one-way quotas on all nine observed "
        "attributes. Each category has a Hamilton-rounded target with lower and upper "
        "bounds of one seat below and above that target. The nine individual "
        "distributions are therefore directly constrained, while none of the twelve "
        "evaluated joint distributions is directly constrained.",
        "",
        "**Learned-metric Fair Greedy Capture.** A nonnegative weighted L1 distance "
        f"is fit to all {pool_size * 10:,} direct choices in the second survey. "
        "For each panel draw, "
        f"{excluded_count} people are first excluded uniformly at random so the "
        f"remaining {pool_size - excluded_count} divide evenly. Balls then expand "
        "among active pool members; "
        f"at each round the first ball containing "
        f"{(pool_size - excluded_count) // panel_size} active people is captured, one "
        "person is sampled uniformly from that ball as its representative, and all "
        f"{(pool_size - excluded_count) // panel_size} are removed. Forty captured "
        "groups therefore yield 40 representatives.",
        "",
        "TV is computed over every category or joint cell observed in the full pool. A value of "
        "zero means exact agreement with the pool distribution. Finer intersections "
        "have more cells and mechanically tend to have larger TV, so comparisons "
        "should be made between methods within a row.",
        "",
        "## Evaluated attribute sets",
        "",
        "| Attribute set | Type | Observed cells | Possible cells |",
        "|---|---|---:|---:|",
    ]
    for row in definitions.itertuples(index=False):
        lines.append(
            f"| {row.intersection} | {row.set_type} | {row.observed_joint_cells} | "
            f"{row.theoretical_joint_cells} |"
        )
    lines.extend([
        "",
        "## Results",
        "",
        "| Attribute set | Quota mean TV | Metric mean TV | Difference | 95% MC interval | Metric better |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for row in comparison.sort_values("intersection_id").itertuples(index=False):
        lines.append(
            f"| {row.intersection} | {row.quota_mean_tv:.3f} | {row.metric_mean_tv:.3f} | "
            f"{row.mean_difference_metric_minus_quota:+.3f} | "
            f"[{row.bootstrap_ci_low:+.3f}, {row.bootstrap_ci_high:+.3f}] | "
            f"{100 * row.metric_better_fraction_all_cross_method_pairs:.1f}% |"
        )
    joint = comparison[comparison["dimensions"] > 1]
    individual = comparison[comparison["dimensions"] == 1]
    joint_better = int((joint["mean_difference_metric_minus_quota"] < 0).sum())
    individual_better = int((individual["mean_difference_metric_minus_quota"] < 0).sum())
    clearly_better = int((comparison["bootstrap_ci_high"] < 0).sum())
    clearly_worse = int((comparison["bootstrap_ci_low"] > 0).sum())
    overlaps_zero = len(comparison) - clearly_better - clearly_worse
    lines.extend([
        "",
        f"Metric Fair Greedy Capture has lower mean TV for **{joint_better} of {len(joint)}** "
        f"joint distributions and **{individual_better} of {len(individual)}** individual "
        "attributes. Across all displayed rows, "
        f"the Monte Carlo interval lies wholly below zero for **{clearly_better}**, "
        f"wholly above zero for **{clearly_worse}**, and overlaps zero for the "
        f"remaining **{overlaps_zero}** row(s). The intervals summarize Monte "
        "Carlo variability in generating panels under these two procedures. They are "
        "not confidence intervals for a wider population or for causal effects.",
        "",
        "The largest mean advantage for metric Fair Greedy Capture occurs for "
        f"**{ranked.iloc[0]['intersection']}** "
        f"({ranked.iloc[0]['mean_difference_metric_minus_quota']:+.3f} TV), while its "
        "largest disadvantage occurs for "
        f"**{ranked.iloc[-1]['intersection']}** "
        f"({ranked.iloc[-1]['mean_difference_metric_minus_quota']:+.3f} TV).",
        "",
        "## Learned metric",
        "",
        "| Attribute | Raw weight | Normalized weight |",
        "|---|---:|---:|",
    ])
    for row in weights.sort_values("normalized_weight", ascending=False).itertuples(index=False):
        lines.append(f"| {row.attribute} | {row.raw_weight:.4f} | {row.normalized_weight:.4f} |")
    lines.extend([
        "",
        "## Interpretation boundary",
        "",
        "This is a finite-pool algorithm comparison. The quota method directly "
        "controls every one-way marginal but not their joint distributions. The "
        "metric method controls no quotas; it tries to cover local neighborhoods "
        "defined by a learned global distance. Lower attribute-set TV indicates "
        "closer reproduction of an observed joint distribution, but it does not by "
        "itself establish a normative fairness guarantee.",
        "",
        "## Algorithmic provenance",
        "",
        "The expanding-radius construction follows Fair Greedy Capture in "
        "[Can a Few Decide for Many? Metric Distortion of Sortition]"
        "(https://arxiv.org/abs/2406.02400): after a ball captures its required number "
        "of active people, the representative is sampled uniformly from that captured "
        f"set. The explicit finite-pool convention here is to exclude {excluded_count} "
        f"uniformly random people before each run, producing "
        f"{pool_size - excluded_count} people and forty equal groups of "
        f"{(pool_size - excluded_count) // panel_size}. Any formal guarantee should "
        "therefore be interpreted conditionally on that trimmed instance. "
        "The budget-transfer "
        "[Expanding Approvals Rule](https://arxiv.org/abs/2312.10369) is a related "
        "but different procedure and is not implemented in this comparison.",
        "",
        f"LEXIMIN supported committees: {quota_metadata['supported_committees']}. "
        "All supported and sampled quota panels passed the quota audit.",
        "",
    ])
    output.write_text("\n".join(lines), encoding="utf-8")


def load_cached_panels(path: Path, method: str, repetitions: int, panel_size: int) -> list[list[str]]:
    frame = pd.read_csv(path, keep_default_na=False)
    part = frame[frame["method"].eq(method)]
    panels = [
        group.sort_values("seat")["respondent_id"].astype(str).tolist()
        for _, group in part.groupby("repetition", sort=True)
    ]
    if len(panels) != repetitions or any(len(panel) != panel_size for panel in panels):
        raise RuntimeError(f"Cached {method} panels do not match requested dimensions")
    return panels


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repetitions", type=int, default=REPETITIONS)
    parser.add_argument("--panel-size", type=int, default=PANEL_SIZE)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument(
        "--reuse-quota-panels", action="store_true",
        help="Reuse quota panels already saved in the output directory.",
    )
    parser.add_argument(
        "--output-dir", type=Path,
        default=ANALYSIS_DIR / "alternative" / "results" / "intersectional_panels",
    )
    args = parser.parse_args()
    if args.panel_size != 40:
        raise ValueError("This registered comparison is defined for panel size 40")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    pool = load_pool()
    features, raw_weights, normalized_weights = fit_full_direct_choice_metric()
    weights = pd.DataFrame({
        "attribute": features,
        "raw_weight": raw_weights,
        "normalized_weight": normalized_weights,
        "training_condition": CONDITION,
        "training_task": "all direct pairwise choices",
        "training_rows": len(pool) * 10,
    })
    distances = participant_distance_matrix(pool, features, normalized_weights)
    metric_panels, capture_diagnostics, exclusions = sample_metric_panels(
        pool, distances, args.panel_size, args.repetitions, args.seed + 1
    )

    panel_path = args.output_dir / "sampled_panel_members.csv"
    if args.reuse_quota_panels and panel_path.exists():
        quota_panels = load_cached_panels(
            panel_path, "quota_leximin", args.repetitions, args.panel_size
        )
        # Reconstruct targets for the audit even when committee generation is cached.
        records = pool[["respondent_id", *features]].to_dict("records")
        targets, _, _, _ = _solver_inputs(records, features, args.panel_size)
        quota_metadata = {
            "algorithm": "released LEXIMIN distribution (cached panels)",
            "features": features,
            "supported_committees": "see prior quota_metadata.json",
            "distribution_audit": "see prior quota_metadata.json",
        }
        metadata_path = args.output_dir / "quota_metadata.json"
        if metadata_path.exists():
            quota_metadata = json.loads(metadata_path.read_text())
    else:
        quota_panels, targets, quota_metadata = sample_leximin_quota_panels(
            pool, features, args.panel_size, args.repetitions, args.seed
        )
    audit_quota_panels(pool, quota_panels, targets, tolerance=1)

    panel_members = pd.concat([
        panels_to_long("quota_leximin", quota_panels),
        panels_to_long("metric_fair_greedy_capture", metric_panels),
    ], ignore_index=True)
    tv_values, definitions = compute_tv_results(pool, {
        "quota_leximin": quota_panels,
        "metric_fair_greedy_capture": metric_panels,
    })
    summary, comparison = summarize_tv(tv_values, args.seed + 2)

    known_ids = set(pool["respondent_id"])
    if not set(panel_members["respondent_id"]) <= known_ids:
        raise RuntimeError("A generated panel contains an unknown respondent ID")
    if len(tv_values) != 2 * args.repetitions * len(ATTRIBUTE_SETS):
        raise RuntimeError("Unexpected number of panel-intersection TV observations")
    if not tv_values["total_variation"].between(0, 1).all():
        raise RuntimeError("TV values fall outside [0, 1]")

    weights.to_csv(args.output_dir / "learned_metric_weights.csv", index=False)
    panel_members.to_csv(panel_path, index=False)
    capture_diagnostics.to_csv(args.output_dir / "metric_capture_diagnostics.csv", index=False)
    exclusions.to_csv(args.output_dir / "metric_capture_exclusions.csv", index=False)
    # Retain the legacy path for downstream code; its rows are now explicitly
    # labeled as pre-capture exclusions rather than post-capture residuals.
    exclusions.to_csv(args.output_dir / "metric_capture_residuals.csv", index=False)
    definitions.to_csv(args.output_dir / "intersection_definitions.csv", index=False)
    tv_values.to_csv(args.output_dir / "intersectional_tv_by_panel.csv", index=False)
    summary.to_csv(args.output_dir / "intersectional_tv_summary.csv", index=False)
    comparison.to_csv(args.output_dir / "intersectional_tv_comparison.csv", index=False)
    (args.output_dir / "quota_targets.json").write_text(json.dumps(targets, indent=2) + "\n")
    (args.output_dir / "quota_metadata.json").write_text(
        json.dumps(quota_metadata, indent=2) + "\n"
    )
    metadata = {
        "condition": CONDITION,
        "pool_size": len(pool),
        "panel_size": args.panel_size,
        "repetitions_per_method": args.repetitions,
        "seed": args.seed,
        "methods": {
            "quota_leximin": (
                "released LEXIMIN distribution; all nine one-way Hamilton targets +/- 1 seat"
            ),
            "metric_fair_greedy_capture": (
                "weighted-L1 Fair Greedy Capture; uniformly exclude n mod k people, "
                "then uniformly select one representative per captured ball"
            ),
        },
        "metric_training": {
            "condition": CONDITION,
            "task": f"all {len(pool) * 10:,} direct pairwise choices",
            "fit": "nonnegative logistic weighted distance with L2 penalty 0.01",
            "normalization": "weights divided by their sum; distance ordering unchanged",
        },
        "capture_size": (len(pool) - len(pool) % args.panel_size) // args.panel_size,
        "uniformly_excluded_people_per_metric_panel": len(pool) % args.panel_size,
        "attribute_sets": [list(features) for features in ATTRIBUTE_SETS],
        "tv_reference": f"full {len(pool)}-person filtered observed pool",
        "uncertainty": "Monte Carlo panel-generation variability only",
    }
    (args.output_dir / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    plot_distributions(
        tv_values, args.output_dir / "intersectional_tv_distributions.png", len(pool)
    )
    plot_distributions(
        tv_values, args.output_dir / "intersectional_tv_violin_distributions.png",
        len(pool),
    )
    plot_boxplot_distributions(
        tv_values, args.output_dir / "intersectional_tv_boxplot_distributions.png",
        len(pool),
    )
    plot_differences(comparison, args.output_dir / "intersectional_tv_mean_differences.png")
    write_results_markdown(
        args.output_dir / "RESULTS.md", definitions, comparison, weights,
        quota_metadata, args.repetitions, args.panel_size, len(pool),
        len(pool) % args.panel_size,
    )
    print(comparison[[
        "intersection", "quota_mean_tv", "metric_mean_tv",
        "mean_difference_metric_minus_quota", "bootstrap_ci_low", "bootstrap_ci_high",
    ]].to_string(index=False))
    print(f"\nWrote outputs to {args.output_dir}")


if __name__ == "__main__":
    main()
