"""Fail-closed validation for the public analysis inputs."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import pandas as pd

from .config import DATA_DIR


FORBIDDEN_COLUMN_PATTERN = re.compile(
    r"prolific|browser|session|worker|email|e[-_ ]?mail|ip[_ -]?address",
    re.IGNORECASE,
)
RESPONDENT_PATTERN = re.compile(r"respondent_\d{4}")

EXPECTED_SCREENING_AUDIT = {
    "survey_1_raw": 1228,
    "survey_1_eligible_before_duration_screen": 1199,
    "survey_1_removed_below_2nd_percentile": 24,
    "survey_1_removed_above_98th_percentile": 24,
    "survey_1_removed_by_duration_screen": 48,
    "survey_1_included": 1151,
    "survey_2_raw": 609,
    "survey_2_eligible_before_duration_screen": 602,
    "survey_2_removed_below_2nd_percentile": 13,
    "survey_2_removed_above_98th_percentile": 13,
    "survey_2_removed_by_duration_screen": 26,
    "survey_2_included": 576,
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _validate_no_platform_identifiers(frame: pd.DataFrame, name: str) -> None:
    forbidden = [
        column for column in frame.columns if FORBIDDEN_COLUMN_PATTERN.search(column)
    ]
    if forbidden:
        raise RuntimeError(f"{name} contains platform-identifier columns: {forbidden}")
    for column in frame.select_dtypes(include="object"):
        values = frame[column].fillna("").astype(str)
        if values.str.contains("browser-", case=False, regex=False).any():
            raise RuntimeError(f"{name}.{column} contains a browser identifier")
        if values.str.contains("@", regex=False).any():
            raise RuntimeError(f"{name}.{column} contains a possible contact identifier")


def validate() -> dict:
    """Validate hashes, de-identification, row counts, and study linkage."""
    manifest = json.loads((DATA_DIR / "manifest.json").read_text())
    screening = manifest.get("screening_audit", {})
    for field, expected in EXPECTED_SCREENING_AUDIT.items():
        if screening.get(field) != expected:
            raise RuntimeError(
                f"Screening audit field {field} must be {expected}; "
                f"found {screening.get(field)}"
            )
    if "inclusive linear-interpolated 2nd--98th percentile" not in screening.get(
        "duration_rule", ""
    ).lower():
        raise RuntimeError("Manifest does not record the audited duration rule")
    for filename, specification in manifest["files"].items():
        path = DATA_DIR / filename
        if not path.is_file():
            raise FileNotFoundError(path)
        actual = _sha256(path)
        if actual != specification["sha256"]:
            raise RuntimeError(
                f"Hash mismatch for {filename}: expected "
                f"{specification['sha256']}, found {actual}"
            )
    for filename, specification in manifest.get("metadata_files", {}).items():
        path = DATA_DIR / filename
        if not path.is_file():
            raise FileNotFoundError(path)
        actual = _sha256(path)
        if actual != specification["sha256"]:
            raise RuntimeError(
                f"Hash mismatch for {filename}: expected "
                f"{specification['sha256']}, found {actual}"
            )

    participants = pd.read_csv(DATA_DIR / "participants.csv", keep_default_na=False)
    comparisons = pd.read_csv(DATA_DIR / "comparisons.csv", keep_default_na=False)
    open_ended = pd.read_csv(
        DATA_DIR / "open_ended_responses.csv", keep_default_na=False
    )
    for name, frame in (
        ("participants.csv", participants),
        ("comparisons.csv", comparisons),
        ("open_ended_responses.csv", open_ended),
    ):
        _validate_no_platform_identifiers(frame, name)
        expected_rows = manifest["files"][name]["rows"]
        if len(frame) != expected_rows:
            raise RuntimeError(
                f"{name} has {len(frame)} rows; expected {expected_rows}"
            )

    released_ids = pd.concat(
        [participants["respondent_id"], comparisons["respondent_id"]],
        ignore_index=True,
    )
    if not released_ids.str.fullmatch(RESPONDENT_PATTERN).all():
        raise RuntimeError("Respondent linkage keys are not release pseudonyms")
    if set(participants["respondent_id"]) != set(comparisons["respondent_id"]):
        raise RuntimeError("Participant and comparison pseudonyms do not align")
    if not open_ended["response_id"].str.fullmatch(r"R\d{3}").all():
        raise RuntimeError("Open-ended response keys are not release pseudonyms")

    participant_counts = Counter(participants["condition"])
    comparison_counts = Counter(
        zip(comparisons["condition"], comparisons["task_type"])
    )
    expected_participants = {
        condition: details["respondents"]
        for condition, details in manifest["conditions"].items()
    }
    if dict(participant_counts) != expected_participants:
        raise RuntimeError("Participant condition counts differ from the manifest")
    for condition, details in manifest["conditions"].items():
        if comparison_counts[(condition, "pairwise")] != details["direct_choices"]:
            raise RuntimeError(f"Direct-choice count mismatch for {condition}")
        if comparison_counts[(condition, "ranking")] != details["ranking_pairs"]:
            raise RuntimeError(f"Ranking-pair count mismatch for {condition}")

    general = participants[
        participants["condition"] == "general_with_party"
    ].set_index("respondent_id")
    concern = participants[
        participants["condition"] == "climate_without_party"
    ].set_index("respondent_id")
    if set(general.index) != set(concern.index):
        raise RuntimeError("Survey 1 task rows do not describe the same respondents")
    shared_columns = [
        column
        for column in general.columns
        if column not in {"condition"}
    ]
    if not general[shared_columns].sort_index().equals(
        concern[shared_columns].sort_index()
    ):
        raise RuntimeError("Survey 1 respondent attributes differ across tasks")

    return {
        "status": "passed",
        "participant_rows": len(participants),
        "comparison_rows": len(comparisons),
        "open_ended_rows": len(open_ended),
        "unique_respondents": int(participants["respondent_id"].nunique()),
        "files": {
            filename: _sha256(DATA_DIR / filename)
            for filename in (
                list(manifest["files"])
                + list(manifest.get("metadata_files", {}))
            )
        },
    }
