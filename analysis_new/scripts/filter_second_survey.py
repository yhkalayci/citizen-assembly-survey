"""Apply the 2nd--98th percentile completion-time screen to Survey 2.

Durations are computed directly from the stored ``started_at`` and
``completed_at`` fields. The percentile distribution contains otherwise-valid
records with demographics and ten valid pairwise choices. Quantiles use linear
interpolation, and observations equal to either cutoff are retained.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "analysis" / "survey2_data.json"
OUTPUT = (
    ROOT / "analysis2" / "correlated" / "batch2"
    / "filtered_data_2_98.json"
)
SUMMARY = (
    ROOT / "analysis2" / "correlated" / "batch2"
    / "duration_filter_summary.json"
)
def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _duration_minutes(record: dict) -> float | None:
    started_at = record.get("started_at")
    completed_at = record.get("completed_at")
    if not started_at or not completed_at:
        return None
    try:
        started = datetime.fromisoformat(str(started_at).replace("Z", "+00:00"))
        completed = datetime.fromisoformat(str(completed_at).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (completed - started).total_seconds() / 60


def _valid_choices(record: dict) -> bool:
    choices = record.get("pairwise_ranking_responses") or []
    return len(choices) == 10 and all(
        choice.get("chosen_candidate_id")
        in {
            (choice.get("candidate1") or {}).get("id"),
            (choice.get("candidate2") or {}).get("id"),
        }
        for choice in choices
    )


def run() -> dict:
    records = json.loads(SOURCE.read_text())
    eligible: list[tuple[dict, float, str]] = []
    exclusions: Counter[str] = Counter()

    for record in records:
        duration = _duration_minutes(record)
        if not record.get("demographic_info"):
            exclusions["missing_demographic_info"] += 1
            continue
        if not _valid_choices(record):
            exclusions["not_ten_valid_pairwise_choices"] += 1
            continue
        if duration is None:
            exclusions["missing_stored_duration"] += 1
            continue
        prompt = (record.get("open_ended_response") or {}).get("question", "")
        eligible.append((record, duration, prompt))

    durations = np.asarray([duration for _, duration, _ in eligible])
    lower, upper = np.quantile(durations, [0.02, 0.98], method="linear")
    retained = [
        record
        for record, duration, _ in eligible
        if lower <= duration <= upper
    ]

    prompt_order = list(dict.fromkeys(prompt for _, _, prompt in eligible))
    wave_summary = {}
    for wave_index, prompt in enumerate(prompt_order, start=1):
        rows = [
            (record, duration)
            for record, duration, row_prompt in eligible
            if row_prompt == prompt
        ]
        wave_summary[f"wave_{wave_index}"] = {
            "eligible_before_duration_screen": len(rows),
            "below_combined_2nd_percentile": int(sum(
                duration < lower for _, duration in rows
            )),
            "above_combined_98th_percentile": int(sum(
                duration > upper for _, duration in rows
            )),
            "retained": int(sum(
                lower <= duration <= upper for _, duration in rows
            )),
        }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(retained, separators=(",", ":")) + "\n")
    summary = {
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": _sha256(SOURCE),
        "output": str(OUTPUT.relative_to(ROOT)),
        "output_sha256": _sha256(OUTPUT),
        "duration_definition": (
            "stored completed_at minus stored started_at"
        ),
        "quantile_scope": "combined otherwise-complete Survey 2 records",
        "quantile_method": "linear interpolation",
        "boundary_rule": "retain durations equal to either cutoff",
        "raw_records": len(records),
        "eligible_before_duration_screen": len(eligible),
        "lower_percentile": 0.02,
        "upper_percentile": 0.98,
        "lower_cutoff_minutes": float(lower),
        "upper_cutoff_minutes": float(upper),
        "below_lower_cutoff": int(sum(
            duration < lower for _, duration, _ in eligible
        )),
        "above_upper_cutoff": int(sum(
            duration > upper for _, duration, _ in eligible
        )),
        "retained_records": len(retained),
        "pre_duration_exclusions": dict(sorted(exclusions.items())),
        "waves": wave_summary,
    }
    SUMMARY.write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
