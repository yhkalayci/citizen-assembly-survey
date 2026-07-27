"""Merge independently trained full-conditional-BT task results."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from run_full_tuned import _write_results_markdown


HERE = Path(__file__).resolve().parent
SCENARIOS = ("general", "climate", "climate_with_party")
SOURCE_DIRECTORIES = tuple(
    HERE / f"results_full_tuned_{scenario}" for scenario in SCENARIOS
)
DESTINATION = HERE / "results_full_tuned"
CSV_FILES = (
    "split_metrics.csv",
    "coefficients.csv",
    "inner_validation_metrics.csv",
    "summary.csv",
)


def merge_results(
    source_directories: tuple[Path, ...] = SOURCE_DIRECTORIES,
    destination: Path = DESTINATION,
) -> dict:
    """Combine one-scenario result directories into the canonical directory."""
    if len(source_directories) != len(SCENARIOS):
        raise ValueError("Exactly one result directory per scenario is required")
    destination.mkdir(parents=True, exist_ok=True)

    merged_frames: dict[str, pd.DataFrame] = {}
    metadata_documents: list[dict] = []
    for source in source_directories:
        metadata_documents.append(
            json.loads((source / "metadata.json").read_text())
        )
    reference = metadata_documents[0]
    stable_keys = (
        "model",
        "formula",
        "interaction_mode",
        "ordinary_intercept",
        "regularization",
        "regularization_c_grid",
        "selection_metric",
        "selection_split_unit",
        "inner_validation_fraction",
        "outer_split_unit",
        "outer_test_fraction",
        "seed",
        "splits",
        "task_scope",
        "comparisons_path",
    )
    for document in metadata_documents[1:]:
        if any(document[key] != reference[key] for key in stable_keys):
            raise RuntimeError("Task result metadata are not compatible")

    for filename in CSV_FILES:
        frame = pd.concat(
            [
                pd.read_csv(source / filename)
                for source in source_directories
            ],
            ignore_index=True,
        )
        frame["scenario"] = pd.Categorical(
            frame["scenario"],
            categories=SCENARIOS,
            ordered=True,
        )
        sort_columns = ["scenario"]
        if "split" in frame:
            sort_columns.append("split")
        if "regularization_c" in frame:
            sort_columns.append("regularization_c")
        if "parameter" in frame:
            sort_columns.append("parameter")
        frame = frame.sort_values(sort_columns).reset_index(drop=True)
        frame["scenario"] = frame["scenario"].astype(str)
        frame.to_csv(destination / filename, index=False)
        merged_frames[filename] = frame

    split_metrics = merged_frames["split_metrics.csv"]
    expected_cells = len(SCENARIOS) * reference["splits"]
    if len(split_metrics) != expected_cells:
        raise RuntimeError(
            f"Expected {expected_cells} split rows, found {len(split_metrics)}"
        )
    split_counts = split_metrics.groupby("scenario")["split"].nunique()
    if not split_counts.eq(reference["splits"]).all():
        raise RuntimeError("Each scenario must contain every expected split")

    metadata = {key: reference[key] for key in stable_keys}
    metadata["scenarios"] = {}
    for document in metadata_documents:
        metadata["scenarios"].update(document["scenarios"])
    (destination / "metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    summary = merged_frames["summary.csv"]
    _write_results_markdown(
        summary,
        tuple(reference["regularization_c_grid"]),
        "full conditional BT",
        destination / "RESULTS.md",
    )
    return {
        "output_dir": str(destination.resolve()),
        "scenarios": list(SCENARIOS),
        "split_rows": len(split_metrics),
    }


if __name__ == "__main__":
    print(json.dumps(merge_results(), indent=2))
