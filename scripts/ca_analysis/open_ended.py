"""Aggregate the released, reviewed Survey 2 open-ended codes."""

from __future__ import annotations

import json
from collections import Counter

import pandas as pd

from .config import DATA_DIR, TABLES_DIR, ensure_output_dirs


DISPLAYED_THEMES = {
    "Political alignment or political views",
    "Climate concern or commitment",
}
NON_ADDITIONAL_THEMES = DISPLAYED_THEMES | {
    "No additional attribute suggested"
}


def run() -> dict:
    """Validate the coding summary and write respondent-level theme counts."""
    ensure_output_dirs()
    metadata = json.loads((DATA_DIR / "open_ended_metadata.json").read_text())
    responses = pd.read_csv(
        DATA_DIR / "open_ended_responses.csv", keep_default_na=False
    )
    counts: Counter[str] = Counter()
    label_lists: list[list[str]] = []
    for labels in responses["themes"]:
        values = list(dict.fromkeys(label for label in labels.split("|") if label))
        label_lists.append(values)
        counts.update(values)

    rows = [
        {
            "theme": theme,
            "participant_count": count,
            "share_of_nonempty_answers": count / len(responses),
        }
        for theme, count in counts.most_common()
        if theme not in NON_ADDITIONAL_THEMES
    ]
    table = pd.DataFrame(rows)
    table.to_csv(TABLES_DIR / "open_ended_theme_counts.csv", index=False)

    summary = {
        "retained_respondents": metadata["retained_respondents"],
        "nonempty_responses": len(responses),
        "blank_responses": metadata["blank_responses"],
        "no_additional_attribute": counts["No additional attribute suggested"],
        "named_additional_theme": sum(
            any(theme not in NON_ADDITIONAL_THEMES for theme in labels)
            for labels in label_lists
        ),
        "multi_label_responses": sum(len(labels) > 1 for labels in label_lists),
    }
    expected = {
        "retained_respondents": 576,
        "nonempty_responses": 261,
        "blank_responses": 315,
        "no_additional_attribute": 64,
        "named_additional_theme": 179,
        "multi_label_responses": 82,
    }
    if summary != expected:
        raise RuntimeError(
            f"Open-ended summary changed: expected {expected}, found {summary}"
        )
    (TABLES_DIR / "open_ended_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n"
    )
    return summary
