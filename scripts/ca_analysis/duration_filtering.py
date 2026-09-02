"""Shared empirical completion-time filtering used to prepare both surveys."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable

import numpy as np


LOWER_PERCENTILE = 0.02
UPPER_PERCENTILE = 0.98
QUANTILE_METHOD = "linear"


def parse_timestamp(value: Any) -> datetime | None:
    """Parse an ISO timestamp, including exports that use a trailing ``Z``."""
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")) if value else None
    except (TypeError, ValueError):
        return None


def duration_minutes(record: dict[str, Any]) -> float | None:
    """Return stored completion time minus stored start time in minutes."""
    start = parse_timestamp(record.get("started_at"))
    end = parse_timestamp(record.get("completed_at"))
    return (end - start).total_seconds() / 60 if start and end else None


def percentile_screen(
    eligible: Iterable[tuple[dict[str, Any], float]],
) -> tuple[list[dict[str, Any]], dict[str, float | int | str]]:
    """Retain the inclusive linear-interpolated 2nd--98th percentile interval.

    Callers must first apply the survey-specific completeness rules. Records
    exactly equal to either computed cutoff are retained.
    """
    rows = list(eligible)
    if not rows:
        raise ValueError("Cannot compute duration percentiles for an empty sample")
    durations = np.asarray([duration for _, duration in rows], dtype=float)
    if not np.isfinite(durations).all():
        raise ValueError("Duration percentile input contains a non-finite value")
    lower, upper = np.quantile(
        durations,
        [LOWER_PERCENTILE, UPPER_PERCENTILE],
        method=QUANTILE_METHOD,
    )
    retained = [record for record, duration in rows if lower <= duration <= upper]
    return retained, {
        "lower_percentile": LOWER_PERCENTILE,
        "upper_percentile": UPPER_PERCENTILE,
        "lower_cutoff_minutes": float(lower),
        "upper_cutoff_minutes": float(upper),
        "below_lower_cutoff": int(np.sum(durations < lower)),
        "above_upper_cutoff": int(np.sum(durations > upper)),
        "retained_records": len(retained),
        "quantile_method": f"{QUANTILE_METHOD} interpolation",
        "boundary_rule": "retain durations equal to either cutoff",
    }
