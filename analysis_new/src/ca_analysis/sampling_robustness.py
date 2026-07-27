"""Panel-size, quota-tolerance, and coarse-intersection robustness audit."""

from __future__ import annotations

import json
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .config import DATA_DIR, DEMOGRAPHIC_ATTRIBUTES, FIGURES_DIR, TABLES_DIR, ensure_output_dirs
from .sampling import total_variation
from .sampling_algorithms import sample_quota_panels


SEED = 20260720
DEFAULT_PANEL_SIZES = (20, 40, 60, 80)
DEFAULT_TOLERANCES = (0, 1, 2)


def _pool(condition: str) -> tuple[list[dict], dict[str, dict], dict[str, float]]:
    frame = pd.read_csv(DATA_DIR / "participants.csv", keep_default_na=False)
    frame = frame[frame["condition"] == condition].copy()
    required = list(DEMOGRAPHIC_ATTRIBUTES) + ["political_alignment", "climate_concern"]
    complete = frame[(frame[required] != "").all(axis=1)].copy()
    complete["age_by_gender"] = complete["age_group"] + " x " + complete["gender"]
    pool = complete[["respondent_id", *required, "age_by_gender"]].to_dict("records")
    by_id = {person["respondent_id"]: person for person in pool}
    counts = Counter(person["climate_concern"] for person in pool)
    shares = {value: count / len(pool) for value, count in sorted(counts.items())}
    return pool, by_id, shares


def _plot(
    summary: pd.DataFrame,
    output_tag: str | None = None,
    pool_size: int | None = None,
) -> None:
    methods = [
        "demographic_quotas", "demographic_plus_party_quotas",
        "demographic_plus_age_gender_quotas", "all_observed_quotas",
    ]
    labels = ["Demographics", "Demographics + party", "Demographics + age x gender", "Direct concern"]
    rows = sorted({
        (int(row.panel_size), int(row.tolerance_seats))
        for row in summary.itertuples() if int(row.tolerance_seats) >= 0
    })
    matrix = np.full((len(rows), len(methods)), np.nan)
    annotations = np.full(matrix.shape, "", dtype=object)
    indexed = summary.set_index(["panel_size", "tolerance_seats", "method"])
    for row_index, (size, tolerance) in enumerate(rows):
        for column_index, method in enumerate(methods):
            record = indexed.loc[(size, tolerance, method)]
            if record["feasibility_rate"] == 0:
                annotations[row_index, column_index] = "infeasible"
            else:
                value = float(record["delta_mean_tv_from_uniform"])
                matrix[row_index, column_index] = value
                annotations[row_index, column_index] = f"{value:+.3f}"
    fig, ax = plt.subplots(figsize=(10.8, 7.2))
    image = ax.imshow(matrix, cmap="RdBu_r", vmin=-0.10, vmax=0.10, aspect="auto")
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            ax.text(j, i, annotations[i, j], ha="center", va="center", fontsize=8)
    ax.set_xticks(range(len(methods)), labels, rotation=20, ha="right")
    ax.set_yticks(range(len(rows)), [f"k={size}, tol={tol}" for size, tol in rows])
    title = "Climate-concern error relative to uniform sampling"
    if output_tag == "first_survey" and pool_size is not None:
        title += f"\nFirst-survey pool (N={pool_size:,})"
    ax.set_title(title, fontweight="bold")
    ax.set_xlabel("Quota schema")
    ax.set_ylabel("Panel size and per-category seat tolerance")
    colorbar = fig.colorbar(image, ax=ax, shrink=0.82)
    colorbar.set_label("Mean TV(quota) - mean TV(uniform)")
    fig.tight_layout()
    suffix = f"_{output_tag}" if output_tag else ""
    fig.savefig(FIGURES_DIR / f"sampling_robustness_heatmap{suffix}.png", dpi=200)
    plt.close(fig)


def run(
    repetitions: int = 100,
    panel_sizes: tuple[int, ...] = DEFAULT_PANEL_SIZES,
    tolerances: tuple[int, ...] = DEFAULT_TOLERANCES,
    output_suffix: str = "",
    condition: str = "climate_with_party",
    output_tag: str | None = None,
) -> dict:
    ensure_output_dirs()
    pool, by_id, pool_share = _pool(condition)
    ids = list(by_id)
    regimes = {
        "demographic_quotas": list(DEMOGRAPHIC_ATTRIBUTES),
        "demographic_plus_party_quotas": list(DEMOGRAPHIC_ATTRIBUTES) + ["political_alignment"],
        "demographic_plus_age_gender_quotas": list(DEMOGRAPHIC_ATTRIBUTES) + ["age_by_gender"],
        "all_observed_quotas": list(DEMOGRAPHIC_ATTRIBUTES) + [
            "political_alignment", "climate_concern",
        ],
    }
    panel_rows: list[dict] = []
    summary_rows: list[dict] = []
    uniform_means: dict[int, float] = {}
    for panel_size in panel_sizes:
        uniform_rng = np.random.default_rng(SEED + panel_size)
        uniform_tv = np.array([
            total_variation(
                list(uniform_rng.choice(ids, size=panel_size, replace=False)), by_id, pool_share
            )
            for _ in range(repetitions)
        ])
        uniform_means[panel_size] = float(uniform_tv.mean())
        for repetition, value in enumerate(uniform_tv):
            panel_rows.append({
                "panel_size": panel_size, "tolerance_seats": -1,
                "method": "uniform_random", "repetition": repetition,
                "total_variation": value,
            })
        summary_rows.append({
            "panel_size": panel_size, "tolerance_seats": -1, "method": "uniform_random",
            "requested_panels": repetitions, "successful_panels": repetitions,
            "feasibility_rate": 1.0, "mean_tv": float(uniform_tv.mean()),
            "median_tv": float(np.median(uniform_tv)),
            "p05_tv": float(np.quantile(uniform_tv, 0.05)),
            "p95_tv": float(np.quantile(uniform_tv, 0.95)),
            "delta_mean_tv_from_uniform": 0.0,
        })
        for tolerance in tolerances:
            for method_index, (method, features) in enumerate(regimes.items()):
                rng = np.random.default_rng(
                    SEED + panel_size * 1000 + tolerance * 100 + method_index
                )
                try:
                    panels, _, _ = sample_quota_panels(
                        pool, features, panel_size, repetitions, rng,
                        tolerance_seats=tolerance,
                    )
                except RuntimeError:
                    panels = []
                values = np.array([
                    total_variation(panel, by_id, pool_share) for panel in panels
                ], dtype=float)
                for repetition, value in enumerate(values):
                    panel_rows.append({
                        "panel_size": panel_size, "tolerance_seats": tolerance,
                        "method": method, "repetition": repetition,
                        "total_variation": value,
                    })
                success = len(values)
                summary_rows.append({
                    "panel_size": panel_size, "tolerance_seats": tolerance, "method": method,
                    "requested_panels": repetitions, "successful_panels": success,
                    "feasibility_rate": success / repetitions,
                    "mean_tv": float(values.mean()) if success else np.nan,
                    "median_tv": float(np.median(values)) if success else np.nan,
                    "p05_tv": float(np.quantile(values, 0.05)) if success else np.nan,
                    "p95_tv": float(np.quantile(values, 0.95)) if success else np.nan,
                    "delta_mean_tv_from_uniform": (
                        float(values.mean()) - uniform_means[panel_size] if success else np.nan
                    ),
                })
    panels = pd.DataFrame(panel_rows)
    summary = pd.DataFrame(summary_rows)
    panels.to_csv(TABLES_DIR / f"sampling_robustness_panels{output_suffix}.csv", index=False)
    summary.to_csv(TABLES_DIR / f"sampling_robustness_summary{output_suffix}.csv", index=False)
    if not output_suffix:
        _plot(summary[summary["method"] != "uniform_random"], output_tag, len(pool))
    metadata = {
        "seed": SEED, "condition": condition, "output_tag": output_tag,
        "pool_size": len(pool), "repetitions_per_cell": repetitions,
        "panel_sizes": list(panel_sizes), "tolerances": list(tolerances),
        "intersection": "age_group x gender marginal cells",
        "sampler": "random-objective feasible-panel MILP; not uniform over feasible panels",
        "feasibility_note": (
            "Constraint feasibility is common to all repeated random objectives; a failed cell is recorded as zero."
        ),
    }
    (TABLES_DIR / f"sampling_robustness_metadata{output_suffix}.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    return metadata


def combine_cells(
    output_tag: str | None = None,
    condition: str = "climate_with_party",
) -> dict:
    """Combine independently generated size/tolerance cells into final outputs."""
    prefix = f"_{output_tag}" if output_tag else ""
    summary_paths = sorted(TABLES_DIR.glob(f"sampling_robustness_summary{prefix}_k*_tol*.csv"))
    panel_paths = sorted(TABLES_DIR.glob(f"sampling_robustness_panels{prefix}_k*_tol*.csv"))
    if not summary_paths or not panel_paths:
        raise RuntimeError("No robustness cell outputs found")
    summary = pd.concat([pd.read_csv(path) for path in summary_paths], ignore_index=True)
    panels = pd.concat([pd.read_csv(path) for path in panel_paths], ignore_index=True)
    uniform_summary = summary[summary["method"] == "uniform_random"].drop_duplicates(
        ["panel_size", "method"]
    )
    quota_summary = summary[summary["method"] != "uniform_random"]
    summary = pd.concat([uniform_summary, quota_summary], ignore_index=True).sort_values(
        ["panel_size", "tolerance_seats", "method"]
    )
    uniform_panels = panels[panels["method"] == "uniform_random"].drop_duplicates(
        ["panel_size", "method", "repetition"]
    )
    quota_panels = panels[panels["method"] != "uniform_random"]
    panels = pd.concat([uniform_panels, quota_panels], ignore_index=True).sort_values(
        ["panel_size", "tolerance_seats", "method", "repetition"]
    )
    panels.to_csv(TABLES_DIR / f"sampling_robustness_panels{prefix}.csv", index=False)
    summary.to_csv(TABLES_DIR / f"sampling_robustness_summary{prefix}.csv", index=False)
    pool_size = len(_pool(condition)[0])
    _plot(quota_summary, output_tag, pool_size)
    metadata = {
        "condition": condition,
        "output_tag": output_tag,
        "pool_size": pool_size,
        "cell_files": len(summary_paths),
        "panel_sizes": sorted(summary["panel_size"].unique().astype(int).tolist()),
        "tolerances": sorted(quota_summary["tolerance_seats"].unique().astype(int).tolist()),
        "repetitions_by_tolerance": {
            str(int(tolerance)): sorted(
                quota_summary.loc[
                    quota_summary["tolerance_seats"] == tolerance, "requested_panels"
                ].unique().astype(int).tolist()
            )
            for tolerance in sorted(quota_summary["tolerance_seats"].unique())
        },
        "sampler": "random-objective feasible-panel MILP; not uniform over feasible panels",
    }
    (TABLES_DIR / f"sampling_robustness_metadata{prefix}.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    return metadata


def run_submission_grid(
    exact_repetitions: int = 15,
    relaxed_repetitions: int = 50,
    condition: str = "climate_with_party",
    output_tag: str | None = None,
) -> dict:
    """Reproduce the submitted grid with more draws in faster relaxed cells."""
    for panel_size in DEFAULT_PANEL_SIZES:
        for tolerance in DEFAULT_TOLERANCES:
            repetitions = exact_repetitions if tolerance == 0 else relaxed_repetitions
            prefix = f"_{output_tag}" if output_tag else ""
            suffix = f"{prefix}_k{panel_size}_tol{tolerance}"
            run(
                repetitions=repetitions, panel_sizes=(panel_size,),
                tolerances=(tolerance,), output_suffix=suffix,
                condition=condition, output_tag=output_tag,
            )
    return combine_cells(output_tag=output_tag, condition=condition)
