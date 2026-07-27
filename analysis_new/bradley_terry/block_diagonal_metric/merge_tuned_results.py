"""Merge independently executed scenario-level nested PSD results."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd


HERE = Path(__file__).resolve().parent
ANALYSIS_DIR = HERE.parent.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.block_diagonal_metric.run_tuned import _write_report  # noqa: E402
from bradley_terry.data import SCENARIOS  # noqa: E402


TABLES = (
    "split_metrics.csv",
    "inner_validation_metrics.csv",
    "block_weights.csv",
    "category_distances.csv",
    "summary.csv",
    "selection_counts.csv",
    "paired_splits_vs_fixed_psd.csv",
    "comparison_vs_fixed_psd.csv",
    "paired_splits_vs_conditional_bt.csv",
    "comparison_vs_conditional_bt.csv",
)


def merge_results(
    source_dir: str | Path = HERE / "results_tuned" / "by_scenario",
    output_dir: str | Path = HERE / "results_tuned",
) -> dict:
    source = Path(source_dir)
    destination = Path(output_dir)
    scenario_dirs = [source / scenario for scenario in SCENARIOS]
    missing = [
        str(directory)
        for directory in scenario_dirs
        if not (directory / "metadata.json").exists()
    ]
    if missing:
        raise FileNotFoundError(f"Missing scenario result directories: {missing}")
    destination.mkdir(parents=True, exist_ok=True)

    merged_tables: dict[str, pd.DataFrame] = {}
    for filename in TABLES:
        frames = [pd.read_csv(directory / filename) for directory in scenario_dirs]
        merged = pd.concat(frames, ignore_index=True)
        merged.to_csv(destination / filename, index=False)
        merged_tables[filename] = merged

    metadata_parts = [
        json.loads((directory / "metadata.json").read_text())
        for directory in scenario_dirs
    ]
    template = metadata_parts[0]
    metadata = {
        **{key: value for key, value in template.items() if key != "scenarios"},
        "execution": (
            "scenario searches executed independently and concatenated; "
            "split definitions and selection rules are identical"
        ),
        "scenarios": {
            scenario: part["scenarios"][scenario]
            for scenario, part in zip(SCENARIOS, metadata_parts)
        },
    }
    (destination / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    _write_report(
        merged_tables["summary.csv"],
        merged_tables["comparison_vs_fixed_psd.csv"],
        merged_tables["comparison_vs_conditional_bt.csv"],
        merged_tables["selection_counts.csv"],
        destination,
    )
    return {
        "output_dir": str(destination.resolve()),
        "scenarios": list(SCENARIOS),
        "split_rows": len(merged_tables["split_metrics.csv"]),
        "validation_rows": len(merged_tables["inner_validation_metrics.csv"]),
    }


if __name__ == "__main__":
    print(json.dumps(merge_results(), indent=2))
