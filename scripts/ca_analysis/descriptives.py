"""Sample-composition tables and standardized differences between studies."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .config import DATA_DIR, DEMOGRAPHIC_ATTRIBUTES, TABLES_DIR, ensure_output_dirs


ATTRIBUTES = list(DEMOGRAPHIC_ATTRIBUTES) + ["political_alignment", "climate_concern"]


def _binary_standardized_difference(first: float, second: float) -> float:
    denominator = np.sqrt((first * (1 - first) + second * (1 - second)) / 2)
    return float((second - first) / denominator) if denominator > 0 else 0.0


def run() -> dict:
    ensure_output_dirs()
    frame = pd.read_csv(DATA_DIR / "participants.csv", keep_default_na=False)
    original = frame[frame["condition"] == "general_with_party"].drop_duplicates("respondent_id")
    later = frame[frame["condition"] == "climate_with_party"].drop_duplicates("respondent_id")
    rows: list[dict] = []
    summaries: list[dict] = []
    for attribute in ATTRIBUTES:
        first_values = original[attribute].replace("", "Missing")
        second_values = later[attribute].replace("", "Missing")
        levels = sorted(set(first_values) | set(second_values))
        total_variation = 0.0
        smds: list[float] = []
        for level in levels:
            first_count = int((first_values == level).sum())
            second_count = int((second_values == level).sum())
            first_share = first_count / len(original)
            second_share = second_count / len(later)
            smd = _binary_standardized_difference(first_share, second_share)
            smds.append(abs(smd))
            total_variation += abs(first_share - second_share) / 2
            rows.append({
                "attribute": attribute, "level": level,
                "original_count": first_count, "original_share": first_share,
                "later_count": second_count, "later_share": second_share,
                "standardized_difference_later_minus_original": smd,
            })
        summaries.append({
            "attribute": attribute, "levels": len(levels),
            "total_variation_between_samples": total_variation,
            "maximum_absolute_standardized_difference": max(smds, default=0.0),
        })
    detail = pd.DataFrame(rows)
    summary = pd.DataFrame(summaries)
    detail.to_csv(TABLES_DIR / "sample_composition.csv", index=False)
    summary.to_csv(TABLES_DIR / "sample_composition_summary.csv", index=False)
    metadata = {
        "original_respondents": int(len(original)),
        "later_respondents": int(len(later)),
        "original_row": "general_with_party (same respondents as climate_without_party)",
        "standardized_difference": (
            "Each category is treated as a binary indicator; positive values indicate a larger later-sample share."
        ),
    }
    (TABLES_DIR / "sample_composition_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    return metadata
