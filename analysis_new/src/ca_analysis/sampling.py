"""Evaluate climate-concern error when panel quotas omit attributes."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .config import DATA_DIR, DEMOGRAPHIC_ATTRIBUTES, FIGURES_DIR, TABLES_DIR, ensure_output_dirs
SEED = 20260719


def total_variation(panel: list[str], by_id: dict[str, dict], pool_share: dict[str, float]) -> float:
    counts = Counter(by_id[respondent_id]["climate_concern"] for respondent_id in panel)
    return 0.5 * sum(abs(counts.get(level, 0) / len(panel) - share) for level, share in pool_share.items())


def plot_results(
    tv_frame: pd.DataFrame,
    output_tag: str | None = None,
    pool_size: int | None = None,
) -> None:
    """Plot quota regimes in increasing order of controlled information."""
    order = [
        "uniform_random",
        "demographic_quotas",
        "demographic_plus_party_quotas",
        "all_observed_quotas",
    ]
    labels = [
        "uniform\nrandom",
        "demographic\nquotas",
        "+ party\nquotas",
        "+ climate-concern\nquotas",
    ]
    values = [tv_frame[tv_frame["method"] == method]["total_variation"] for method in order]
    fig, ax = plt.subplots(figsize=(9.0, 3.5))
    ax.boxplot(values, tick_labels=labels, showfliers=False)
    means = [float(value.mean()) for value in values]
    ax.scatter(
        range(1, len(order) + 1),
        means,
        marker="D",
        color="#2369a2",
        s=48,
        zorder=3,
    )
    for position, mean in enumerate(means, start=1):
        ax.annotate(
            f"{mean:.3f}",
            (position, mean),
            xytext=(0, 7),
            textcoords="offset points",
            ha="center",
            fontsize=16,
            color="#174a70",
        )
    ax.set_ylabel("Climate-concern TV distance", fontsize=15)
    title = "Climate-concern representation error"
    if output_tag == "first_survey" and pool_size is not None:
        title += f"\nFirst-survey pool (N={pool_size:,})"
    ax.set_title(title, fontweight="bold", fontsize=18, pad=4)
    ax.tick_params(axis="x", labelsize=15)
    ax.tick_params(axis="y", labelsize=14)
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout(pad=0.4)
    tag = f"_{output_tag}" if output_tag else ""
    fig.savefig(FIGURES_DIR / f"sampling_climate_tv{tag}.png", dpi=200)
    plt.close(fig)


def run(
    panel_size: int = 40,
    repetitions: int = 250,
    condition: str = "climate_with_party",
    output_tag: str | None = None,
) -> dict:
    ensure_output_dirs()
    frame = pd.read_csv(DATA_DIR / "participants.csv", keep_default_na=False)
    frame = frame[frame["condition"] == condition].copy()
    required = list(DEMOGRAPHIC_ATTRIBUTES) + ["political_alignment", "climate_concern"]
    complete = frame[(frame[required] != "").all(axis=1)].copy()
    pool = complete[["respondent_id", *required]].to_dict("records")
    by_id = {person["respondent_id"]: person for person in pool}
    pool_counts = Counter(person["climate_concern"] for person in pool)
    pool_share = {level: count / len(pool) for level, count in sorted(pool_counts.items())}
    rng = np.random.default_rng(SEED)

    uniform_panels = [
        list(rng.choice(list(by_id), size=panel_size, replace=False)) for _ in range(repetitions)
    ]
    tv_rows, level_rows = [], []
    for repetition, panel in enumerate(uniform_panels):
        tv_rows.append({
            "method": "uniform_random", "repetition": repetition,
            "total_variation": total_variation(panel, by_id, pool_share),
        })
        counts = Counter(by_id[respondent_id]["climate_concern"] for respondent_id in panel)
        for level, target in pool_share.items():
            level_rows.append({
                "method": "uniform_random", "repetition": repetition,
                "climate_concern": level, "pool_share": target,
                "panel_share": counts.get(level, 0) / panel_size,
                "signed_error": counts.get(level, 0) / panel_size - target,
            })

    regimes = (
        "demographic_quotas",
        "demographic_plus_party_quotas",
        "all_observed_quotas",
    )
    leximin_metadata = {}
    for method in regimes:
        tag = f"{output_tag}_" if output_tag else ""
        prefix = TABLES_DIR / f"flanigan_leximin_{tag}{method}"
        tv_path = Path(f"{prefix}_climate_tv.csv")
        level_path = Path(f"{prefix}_climate_level_errors.csv")
        metadata_path = Path(f"{prefix}_metadata.json")
        if not tv_path.exists() or not level_path.exists() or not metadata_path.exists():
            raise FileNotFoundError(
                f"Missing exact LEXIMIN output for {method}. Run "
                "analysis/scripts/run_flanigan_leximin.py --all-regimes first."
            )
        values = pd.read_csv(tv_path)
        if len(values) != repetitions:
            raise RuntimeError(f"Expected {repetitions} LEXIMIN panels for {method}")
        for row in values.itertuples(index=False):
            tv_rows.append({
                "method": method, "repetition": int(row.repetition),
                "total_variation": float(row.total_variation),
            })
        level_values = pd.read_csv(level_path)
        for row in level_values.itertuples(index=False):
            level_rows.append({
                "method": method, "repetition": int(row.repetition),
                "climate_concern": row.climate_concern,
                "pool_share": float(row.pool_share),
                "panel_share": float(row.panel_share),
                "signed_error": float(row.signed_error),
            })
        leximin_metadata[method] = json.loads(metadata_path.read_text())
    tv_frame = pd.DataFrame(tv_rows)
    level_frame = pd.DataFrame(level_rows)
    summary = tv_frame.groupby("method")["total_variation"].agg(
        mean="mean", median="median", p05=lambda x: x.quantile(0.05),
        p95=lambda x: x.quantile(0.95), maximum="max",
    ).reset_index()
    suffix = f"_{output_tag}" if output_tag else ""
    tv_frame.to_csv(TABLES_DIR / f"sampling_tv_by_panel{suffix}.csv", index=False)
    level_frame.to_csv(TABLES_DIR / f"sampling_climate_level_errors{suffix}.csv", index=False)
    summary.to_csv(TABLES_DIR / f"sampling_tv_summary{suffix}.csv", index=False)
    metadata = {
        "seed": SEED, "condition": condition, "output_tag": output_tag,
        "pool_size": len(pool), "panel_size": panel_size,
        "repetitions": repetitions, "pool_climate_distribution": pool_share,
        "quota_sampler": "Flanigan et al. (2021) released LEXIMIN implementation",
        "leximin_regimes": leximin_metadata,
    }
    (TABLES_DIR / f"sampling_metadata{suffix}.json").write_text(json.dumps(metadata, indent=2) + "\n")

    plot_results(tv_frame, output_tag, len(pool))
    return metadata
