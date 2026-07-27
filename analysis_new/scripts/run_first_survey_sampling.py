"""Run the 250-panel omitted-concern audit on the first-survey pool."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ca_analysis.flanigan_leximin import run_all_regimes
from ca_analysis.sampling import run as aggregate_sampling
from ca_analysis.config import DATA_DIR, DEMOGRAPHIC_ATTRIBUTES


def validate_first_survey_pool() -> None:
    """Verify that the two first-survey task rows encode one common pool."""
    frame = pd.read_csv(DATA_DIR / "participants.csv", keep_default_na=False)
    general = frame[frame["condition"] == "general_with_party"].set_index("respondent_id")
    climate = frame[frame["condition"] == "climate_without_party"].set_index("respondent_id")
    if not general.index.is_unique or not climate.index.is_unique:
        raise RuntimeError("First-survey task rows are not unique by respondent")
    if set(general.index) != set(climate.index):
        raise RuntimeError("First-survey respondent IDs do not align across tasks")
    climate = climate.loc[general.index]
    attributes = [
        *DEMOGRAPHIC_ATTRIBUTES, "political_alignment", "climate_concern",
    ]
    mismatches = [attribute for attribute in attributes if not general[attribute].equals(climate[attribute])]
    if mismatches:
        raise RuntimeError(f"First-survey attributes differ across task rows: {mismatches}")
    if (general[attributes] == "").any(axis=None):
        raise RuntimeError("First-survey sampling attributes contain missing values")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-size", type=int, default=40)
    parser.add_argument("--repetitions", type=int, default=250)
    parser.add_argument(
        "--reuse-leximin", action="store_true",
        help="Aggregate existing first-survey LEXIMIN outputs without refitting",
    )
    args = parser.parse_args()
    validate_first_survey_pool()
    if not args.reuse_leximin:
        run_all_regimes(
            panel_size=args.panel_size,
            repetitions=args.repetitions,
            condition="general_with_party",
            output_tag="first_survey",
        )
    result = aggregate_sampling(
        panel_size=args.panel_size,
        repetitions=args.repetitions,
        condition="general_with_party",
        output_tag="first_survey",
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
