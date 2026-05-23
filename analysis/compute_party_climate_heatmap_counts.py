"""Compute the party x climate-concern matrix used by the heatmap.

This mirrors the heatmap data preparation: count demographic pairs, then
row-normalize within party for display. The backend sampler uses the count
matrix, not the rounded normalized matrix.
"""

from __future__ import annotations

import json
from pathlib import Path


DATA_PATH = Path(__file__).resolve().parent / "clean" / "data2.json"
PARTY_DEMOGRAPHIC_ID = "12"
CONCERN_DEMOGRAPHIC_ID = "14"

PARTIES = [
    "Labour",
    "Conservative",
    "Reform",
    "Green",
    "Other/ None of the above",
    "Liberal Democrat",
    "Scottish National Party",
    "Plaid Cymru",
]

CONCERNS = [
    "Not at all",
    "Not Very Concerned",
    "Fairly Concerned",
    "Very Concerned",
]


def compute_party_climate_counts(data_path: Path = DATA_PATH) -> dict[str, dict[str, int]]:
    data = json.loads(data_path.read_text())
    counts = {party: {concern: 0 for concern in CONCERNS} for party in PARTIES}

    for row in data:
        demographics = row.get("demographic_info", {})
        party = demographics.get(PARTY_DEMOGRAPHIC_ID)
        concern = demographics.get(CONCERN_DEMOGRAPHIC_ID)

        if party in counts and concern in counts[party]:
            counts[party][concern] += 1

    return counts


def row_normalize(counts: dict[str, dict[str, int]]) -> dict[str, dict[str, float]]:
    normalized = {}
    for party, concern_counts in counts.items():
        total = sum(concern_counts.values())
        normalized[party] = {
            concern: count / total if total else 0.0
            for concern, count in concern_counts.items()
        }
    return normalized


if __name__ == "__main__":
    counts = compute_party_climate_counts()
    normalized = row_normalize(counts)

    print("Counts:")
    for party in PARTIES:
        print(f"{party}: {[counts[party][concern] for concern in CONCERNS]}")

    print("\nRow-normalized, rounded as in heatmap:")
    for party in PARTIES:
        print(f"{party}: {[round(normalized[party][concern], 2) for concern in CONCERNS]}")
