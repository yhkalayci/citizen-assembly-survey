"""Analyze direct choices that pit a party match against a climate match."""

from __future__ import annotations

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .config import DATA_DIR, DEMOGRAPHIC_ATTRIBUTES, FIGURES_DIR, TABLES_DIR, ensure_output_dirs


CONDITION = "climate_with_party"


def build_dilemmas(comparisons: pd.DataFrame) -> pd.DataFrame:
    """Return cross-cue dilemmas and the other-attribute match advantage."""
    direct = comparisons[
        (comparisons["condition"] == CONDITION)
        & (comparisons["task_type"] == "pairwise")
    ]
    rows: list[dict] = []
    for comparison in direct.itertuples(index=False):
        values = comparison._asdict()
        respondent_party = values["respondent_political_alignment"]
        respondent_climate = values["respondent_climate_concern"]
        if not respondent_party or not respondent_climate:
            continue

        party_matches = [
            values[f"candidate{side}_political_alignment"] == respondent_party
            for side in (1, 2)
        ]
        climate_matches = [
            values[f"candidate{side}_climate_concern"] == respondent_climate
            for side in (1, 2)
        ]
        # Exactly one candidate must match each cue and the cue matches must
        # point to different candidates.
        if sum(party_matches) != 1 or sum(climate_matches) != 1:
            continue
        party_side = 1 if party_matches[0] else 2
        climate_side = 1 if climate_matches[0] else 2
        if party_side == climate_side:
            continue

        def other_match_count(side: int) -> int:
            return sum(
                bool(values[f"respondent_{attribute}"])
                and bool(values[f"candidate{side}_{attribute}"])
                and values[f"candidate{side}_{attribute}"] == values[f"respondent_{attribute}"]
                for attribute in DEMOGRAPHIC_ATTRIBUTES
            )

        party_other_matches = other_match_count(party_side)
        climate_other_matches = other_match_count(climate_side)
        chosen_side = int(values["chosen_side"])
        rows.append({
            "respondent_id": values["respondent_id"],
            "task_index": int(values["task_index"]),
            "party_match_side": party_side,
            "climate_match_side": climate_side,
            "chosen_side": chosen_side,
            "party_match_chosen": chosen_side == party_side,
            "climate_match_chosen": chosen_side == climate_side,
            "party_other_matches": party_other_matches,
            "climate_other_matches": climate_other_matches,
            "other_match_advantage_for_party": party_other_matches - climate_other_matches,
        })
    return pd.DataFrame(rows)


def summarize_advantage(dilemmas: pd.DataFrame) -> pd.DataFrame:
    counts = (
        dilemmas.groupby(["other_match_advantage_for_party", "climate_match_chosen"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=[False, True], fill_value=0)
        .rename(columns={False: "party_match_chosen", True: "climate_match_chosen"})
    )
    counts["dilemmas"] = counts["party_match_chosen"] + counts["climate_match_chosen"]
    counts["climate_match_share"] = counts["climate_match_chosen"] / counts["dilemmas"]
    return counts.reset_index().sort_values("other_match_advantage_for_party")


def plot_advantage_histogram(summary: pd.DataFrame, dilemma_count: int) -> None:
    x = summary["other_match_advantage_for_party"].astype(int).to_numpy()
    party = summary["party_match_chosen"].to_numpy()
    climate = summary["climate_match_chosen"].to_numpy()
    fig, ax = plt.subplots(figsize=(8.8, 3.6))
    ax.bar(x, party, label="Party match", color="#c44e52", alpha=0.9)
    ax.bar(
        x, climate, bottom=party,
        label="Climate-concern match", color="#3274a1", alpha=0.9,
    )
    ax.axvline(0, color="#444444", linewidth=1)
    ax.set_xticks(np.arange(int(x.min()), int(x.max()) + 1))
    ax.set_xlabel(
        "Other-match advantage for party-matching candidate",
        fontsize=17,
        labelpad=4,
    )
    ax.set_ylabel("Dilemma choices", fontsize=17)
    ax.set_title(
        f"Party versus climate concern (N={dilemma_count:,})",
        fontsize=19,
        pad=5,
    )
    ax.tick_params(axis="both", labelsize=16)
    ax.legend(
        frameon=False,
        fontsize=16,
        handlelength=1.7,
        loc="upper right",
    )
    ax.grid(axis="y", alpha=0.22)
    fig.tight_layout(pad=0.45)
    fig.savefig(FIGURES_DIR / "party_vs_climate_dilemma_other_attribute_advantage.png", dpi=200)
    plt.close(fig)


def run() -> dict:
    ensure_output_dirs()
    comparisons = pd.read_csv(DATA_DIR / "comparisons.csv", keep_default_na=False)
    dilemmas = build_dilemmas(comparisons)
    if dilemmas.empty:
        raise RuntimeError("No party-versus-climate cross-cue dilemmas found")
    advantage = summarize_advantage(dilemmas)
    dilemmas.to_csv(TABLES_DIR / "party_vs_climate_dilemmas.csv", index=False)
    advantage.to_csv(TABLES_DIR / "party_vs_climate_dilemma_advantage_counts.csv", index=False)
    summary = {
        "condition": CONDITION,
        "definition": (
            "Exactly one candidate matches the respondent's party, exactly one "
            "matches climate concern, and those are different candidates."
        ),
        "other_attributes": list(DEMOGRAPHIC_ATTRIBUTES),
        "dilemmas": int(len(dilemmas)),
        "respondents": int(dilemmas["respondent_id"].nunique()),
        "party_match_chosen": int(dilemmas["party_match_chosen"].sum()),
        "climate_match_chosen": int(dilemmas["climate_match_chosen"].sum()),
    }
    (TABLES_DIR / "party_vs_climate_dilemma_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n"
    )
    plot_advantage_histogram(advantage, summary["dilemmas"])
    return summary
