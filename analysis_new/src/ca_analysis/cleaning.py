"""Normalize raw exports into analysis-ready participant and choice tables.

Cleaning rules are deliberately centralized here. No analysis script reads the
raw JSON directly; every downstream result uses the CSVs and manifest produced
by this module.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from .config import (
    ALL_ATTRIBUTES, CANDIDATE_ATTRIBUTE_MAP, CONDITIONS, CORRELATED_DEMOGRAPHIC_MAP,
    CORRELATED_FILTER_SUMMARY, CORRELATED_SOURCE, DATA_DIR,
    INDEPENDENT_DEMOGRAPHIC_MAP, INDEPENDENT_SOURCE, ensure_output_dirs,
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _parse_timestamp(value: Any) -> datetime | None:
    try:
        return datetime.fromisoformat(value) if value else None
    except (TypeError, ValueError):
        return None


def _duration_minutes(record: dict[str, Any]) -> float | None:
    start = _parse_timestamp(record.get("started_at"))
    end = _parse_timestamp(record.get("completed_at"))
    return (end - start).total_seconds() / 60 if start and end else None


def _map_demographics(raw: dict[str, Any], mapping: dict[str, str]) -> dict[str, str]:
    return {
        mapping[str(key)]: str(value).strip()
        for key, value in (raw or {}).items()
        if str(key) in mapping and value is not None and str(value).strip()
    }


def _normalize_candidate(raw: dict[str, Any]) -> dict[str, str]:
    candidate = {"candidate_id": str(raw.get("id", ""))}
    for raw_name, clean_name in CANDIDATE_ATTRIBUTE_MAP.items():
        value = raw.get(raw_name)
        if value is not None and str(value).strip():
            candidate.setdefault(clean_name, str(value).strip())
    return candidate


def _independent_eligibility(record: dict[str, Any]) -> tuple[bool, str]:
    demo = _map_demographics(record.get("demographic_info") or {}, INDEPENDENT_DEMOGRAPHIC_MAP)
    if demo.get("country") != "UK":
        return False, "not_uk"
    if not record.get("completed_at"):
        return False, "missing_completion"
    duration = _duration_minutes(record)
    if duration is None:
        return False, "missing_duration"
    return True, "eligible_before_duration_screen"


def _condition_records() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    independent = json.loads(INDEPENDENT_SOURCE.read_text())
    correlated = json.loads(CORRELATED_SOURCE.read_text())
    correlated_filter = json.loads(CORRELATED_FILTER_SUMMARY.read_text())
    reasons: Counter[str] = Counter()
    eligible_independent: list[tuple[dict[str, Any], float]] = []
    for record in independent:
        keep, reason = _independent_eligibility(record)
        reasons[reason] += 1
        if keep:
            duration = _duration_minutes(record)
            assert duration is not None
            eligible_independent.append((record, duration))
    independent_durations = np.asarray(
        [duration for _, duration in eligible_independent],
        dtype=float,
    )
    independent_lower, independent_upper = np.quantile(
        independent_durations,
        [0.02, 0.98],
        method="linear",
    )
    included_independent = [
        record
        for record, duration in eligible_independent
        if independent_lower <= duration <= independent_upper
    ]
    reasons["below_independent_2nd_percentile"] = int(sum(
        duration < independent_lower for _, duration in eligible_independent
    ))
    reasons["above_independent_98th_percentile"] = int(sum(
        duration > independent_upper for _, duration in eligible_independent
    ))
    reasons["independent_included"] = len(included_independent)
    # Survey 2 has already passed the reproducible combined-sample 2nd--98th
    # percentile duration screen. Recheck its analysis eligibility here.
    included_correlated = []
    for record in correlated:
        if not record.get("demographic_info"):
            reasons["joint_missing_demographics"] += 1
        elif len(record.get("pairwise_ranking_responses") or []) != 10:
            reasons["joint_not_10_pairwise"] += 1
        else:
            reasons["joint_included"] += 1
            included_correlated.append(record)
    return included_independent + included_correlated, {
        "independent_raw": len(independent),
        "joint_raw": len(correlated),
        "joint_prefilter_raw": correlated_filter["raw_records"],
        "joint_eligible_before_duration_screen": correlated_filter[
            "eligible_before_duration_screen"
        ],
        "joint_removed_by_duration_screen": (
            correlated_filter["below_lower_cutoff"]
            + correlated_filter["above_upper_cutoff"]
        ),
        "joint_duration_cutoffs_minutes": [
            correlated_filter["lower_cutoff_minutes"],
            correlated_filter["upper_cutoff_minutes"],
        ],
        "independent_eligible_before_duration_screen": len(eligible_independent),
        "independent_removed_by_duration_screen": (
            reasons["below_independent_2nd_percentile"]
            + reasons["above_independent_98th_percentile"]
        ),
        "independent_duration_cutoffs_minutes": [
            float(independent_lower),
            float(independent_upper),
        ],
        "independent_included": len(included_independent),
        "joint_included": len(included_correlated),
        "exclusion_counts": dict(sorted(reasons.items())),
        "independent_ids": {id(record) for record in included_independent},
        "joint_ids": {id(record) for record in included_correlated},
    }


def clean() -> dict[str, Any]:
    ensure_output_dirs()
    records, audit = _condition_records()
    independent_ids = audit.pop("independent_ids")
    joint_ids = audit.pop("joint_ids")
    participants: list[dict[str, Any]] = []
    comparisons: list[dict[str, Any]] = []
    condition_counts: Counter[str] = Counter()
    raw_respondent_ids = sorted({
        str(record.get("browser_id", "")) for record in records
        if str(record.get("browser_id", ""))
    })
    respondent_id_map = {
        raw_id: f"respondent_{index:04d}"
        for index, raw_id in enumerate(raw_respondent_ids, start=1)
    }

    for record in records:
        is_joint = id(record) in joint_ids
        mapping = CORRELATED_DEMOGRAPHIC_MAP if is_joint else INDEPENDENT_DEMOGRAPHIC_MAP
        source = "correlated" if is_joint else "independent"
        demo = _map_demographics(record.get("demographic_info") or {}, mapping)
        # Direct platform identifiers are discarded at the clean-data boundary.
        # Stable pseudonyms retain only the cross-task linkage required by the
        # original repeated-respondent design.
        demo.pop("prolific_id", None)
        raw_respondent_id = str(record.get("browser_id", ""))
        respondent_id = respondent_id_map[raw_respondent_id]
        eligible_conditions = [
            name for name, spec in CONDITIONS.items() if spec["source"] == source
        ]

        for condition in eligible_conditions:
            spec = CONDITIONS[condition]
            topic_pairs = [
                pair for pair in (record.get("pairwise_ranking_responses") or [])
                if pair.get("topic") == spec["topic"]
            ]
            topic_rankings = [
                ranking for ranking in (record.get("ranking_responses") or [])
                if ranking.get("topic") == spec["topic"]
            ]
            if not topic_pairs and not topic_rankings:
                continue
            participant = {"condition": condition, "respondent_id": respondent_id, **demo}
            participants.append(participant)
            condition_counts[condition] += 1

            for task_index, pair in enumerate(topic_pairs):
                c1 = _normalize_candidate(pair.get("candidate1") or {})
                c2 = _normalize_candidate(pair.get("candidate2") or {})
                chosen = str(pair.get("chosen_candidate_id", ""))
                if not c1["candidate_id"] or not c2["candidate_id"] or chosen not in {
                    c1["candidate_id"], c2["candidate_id"]
                }:
                    continue
                comparisons.append(_comparison_row(
                    condition, respondent_id, "pairwise", task_index, demo, c1, c2,
                    1 if chosen == c1["candidate_id"] else 2,
                ))

            for block_index, ranking in enumerate(topic_rankings):
                candidates = {
                    str(candidate.get("id")): _normalize_candidate(candidate)
                    for candidate in (ranking.get("candidates") or []) if candidate.get("id")
                }
                ordered_ids = [str(value) for value in (ranking.get("ranking") or [])]
                ordered_ids = [value for value in ordered_ids if value in candidates]
                for i, winner_id in enumerate(ordered_ids):
                    for j in range(i + 1, len(ordered_ids)):
                        loser_id = ordered_ids[j]
                        comparisons.append(_comparison_row(
                            condition, respondent_id, "ranking", block_index * 100 + i * 10 + j,
                            demo, candidates[winner_id], candidates[loser_id], 1,
                        ))

    participant_fields = ["condition", "respondent_id", "country", *ALL_ATTRIBUTES]
    comparison_fields = [
        "condition", "respondent_id", "task_type", "task_index", "chosen_side",
        *[f"respondent_{attr}" for attr in ALL_ATTRIBUTES],
        *[f"candidate1_{attr}" for attr in ALL_ATTRIBUTES],
        *[f"candidate2_{attr}" for attr in ALL_ATTRIBUTES],
    ]
    _write_csv(DATA_DIR / "participants.csv", participants, participant_fields)
    _write_csv(DATA_DIR / "comparisons.csv", comparisons, comparison_fields)

    data_summary = _data_summary(participants)
    (DATA_DIR / "data_summary.json").write_text(json.dumps(data_summary, indent=2) + "\n")

    manifest = {
        "schema_version": 1,
        "sources": {
            "independent": {"path": str(INDEPENDENT_SOURCE.relative_to(INDEPENDENT_SOURCE.parents[2])), "sha256": _sha256(INDEPENDENT_SOURCE)},
            "correlated": {"path": str(CORRELATED_SOURCE.relative_to(CORRELATED_SOURCE.parents[3])), "sha256": _sha256(CORRELATED_SOURCE)},
            "correlated_filter_summary": {
                "path": str(CORRELATED_FILTER_SUMMARY.relative_to(CORRELATED_FILTER_SUMMARY.parents[3])),
                "sha256": _sha256(CORRELATED_FILTER_SUMMARY),
            },
        },
        "rules": {
            "independent": [
                "country == UK",
                "completed_at and reconstructable duration present",
                "linear 2nd-98th percentile duration screen",
            ],
            "correlated": [
                "otherwise complete record with stored started_at and completed_at",
                "combined-sample linear 2nd-98th percentile duration screen",
                "demographic_info present", "exactly 10 pairwise responses",
            ],
            "choices": ["known topic", "two candidate IDs", "chosen ID matches one candidate"],
            "rankings": "Each ranking is expanded into every ordered winner-loser pair.",
            "deidentification": (
                "Browser and Prolific identifiers are discarded; stable respondent_NNNN "
                "pseudonyms preserve only the within-study task linkage required for analysis."
            ),
        },
        "conditions": {
            name: {"label": spec["label"], "topic": spec["topic"], "attributes": list(spec["attributes"])}
            for name, spec in CONDITIONS.items()
        },
        "audit": audit,
        "output_counts": {
            "participants": len(participants), "comparisons": len(comparisons),
            "participants_by_condition": dict(condition_counts),
            "comparisons_by_condition_and_task": {
                f"{condition}/{task}": sum(
                    row["condition"] == condition and row["task_type"] == task for row in comparisons
                )
                for condition in CONDITIONS for task in ("pairwise", "ranking")
            },
        },
    }
    (DATA_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def _data_summary(participants: list[dict[str, Any]]) -> dict[str, Any]:
    """Counts and the respondent-level party/climate association in the joint batch."""
    summary: dict[str, Any] = {"conditions": {}}
    for condition in CONDITIONS:
        rows = [row for row in participants if row["condition"] == condition]
        summary["conditions"][condition] = {
            "respondents": len(rows),
            "attribute_counts": {
                attribute: dict(sorted(Counter(
                    row.get(attribute, "") or "Missing" for row in rows
                ).items()))
                for attribute in CONDITIONS[condition]["attributes"]
            },
        }
    joint = [row for row in participants if row["condition"] == "climate_with_party"]
    parties = sorted({row["political_alignment"] for row in joint})
    concerns = sorted({row["climate_concern"] for row in joint})
    observed = [[
        sum(row["political_alignment"] == party and row["climate_concern"] == concern for row in joint)
        for concern in concerns
    ] for party in parties]
    row_totals = [sum(row) for row in observed]
    column_totals = [sum(observed[i][j] for i in range(len(parties))) for j in range(len(concerns))]
    total = len(joint)
    chi_square = 0.0
    for i in range(len(parties)):
        for j in range(len(concerns)):
            expected = row_totals[i] * column_totals[j] / total
            if expected > 0:
                chi_square += (observed[i][j] - expected) ** 2 / expected
    denominator = total * min(len(parties) - 1, len(concerns) - 1)
    cramers_v = math.sqrt(chi_square / denominator) if denominator else 0.0
    summary["joint_party_climate_association"] = {
        "rows": parties, "columns": concerns, "counts": observed,
        "chi_square": chi_square, "cramers_v": cramers_v,
        "note": "Descriptive association among respondents; candidate-profile match indicators are randomized separately.",
    }
    return summary


def _comparison_row(condition, respondent_id, task_type, task_index, demo, c1, c2, chosen_side):
    row = {
        "condition": condition, "respondent_id": respondent_id, "task_type": task_type,
        "task_index": task_index, "chosen_side": chosen_side,
    }
    for attribute in ALL_ATTRIBUTES:
        row[f"respondent_{attribute}"] = demo.get(attribute, "")
        row[f"candidate1_{attribute}"] = c1.get(attribute, "")
        row[f"candidate2_{attribute}"] = c2.get(attribute, "")
    return row


def _write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
