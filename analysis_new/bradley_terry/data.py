"""Audited choice-data adapter and respondent-level splitting."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ca_analysis.config import CONDITIONS


SCENARIOS = {
    "general": {
        "condition": "general_with_party",
        "label": "General assembly",
    },
    "climate": {
        "condition": "climate_without_party",
        "label": "Climate assembly",
    },
    "climate_with_party": {
        "condition": "climate_with_party",
        "label": "Climate assembly with party",
    },
}


@dataclass(frozen=True)
class ChoiceDataset:
    """Aligned rows for one Bradley--Terry scenario."""

    scenario: str
    condition: str
    label: str
    attributes: tuple[str, ...]
    frame: pd.DataFrame
    source_rows: int
    excluded_incomplete_rows: int

    @property
    def respondent_ids(self) -> np.ndarray:
        return self.frame["respondent_id"].astype(str).to_numpy()

    @property
    def y(self) -> np.ndarray:
        return (self.frame["chosen_side"].to_numpy(int) == 1).astype(int)

    @property
    def task_types(self) -> np.ndarray:
        return self.frame["task_type"].astype(str).to_numpy()

    def profiles(
        self,
        mask: np.ndarray | None = None,
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, np.ndarray]:
        selected = self.frame if mask is None else self.frame.loc[mask]

        def profile(prefix: str) -> pd.DataFrame:
            columns = [f"{prefix}_{attribute}" for attribute in self.attributes]
            result = selected.loc[:, columns].copy()
            result.columns = list(self.attributes)
            return result.reset_index(drop=True)

        outcomes = (selected["chosen_side"].to_numpy(int) == 1).astype(int)
        return (
            profile("respondent"),
            profile("candidate1"),
            profile("candidate2"),
            outcomes,
        )


def load_scenario(
    comparisons_path: str | Path,
    scenario: str,
    task_scope: str = "direct",
) -> ChoiceDataset:
    """Load one condition from the deidentified comparison table."""
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario}")
    if task_scope not in {"direct", "all"}:
        raise ValueError("task_scope must be 'direct' or 'all'")

    definition = SCENARIOS[scenario]
    condition = definition["condition"]
    attributes = tuple(CONDITIONS[condition]["attributes"])
    frame = pd.read_csv(comparisons_path, keep_default_na=False)
    subset = frame[frame["condition"] == condition].copy()
    if task_scope == "direct":
        subset = subset[subset["task_type"] == "pairwise"].copy()
    else:
        subset = subset[subset["task_type"].isin(["pairwise", "ranking"])].copy()
    source_rows = len(subset)

    required = ["respondent_id", "chosen_side", "task_type", "task_index"]
    for attribute in attributes:
        required.extend(
            [
                f"respondent_{attribute}",
                f"candidate1_{attribute}",
                f"candidate2_{attribute}",
            ]
        )
    missing_columns = [column for column in required if column not in subset]
    if missing_columns:
        raise ValueError(f"Comparison table is missing columns: {missing_columns}")
    complete = (subset[required].astype(str) != "").all(axis=1)
    valid_choice = subset["chosen_side"].isin([1, 2])
    filtered = subset.loc[complete & valid_choice, required].reset_index(drop=True)
    if task_scope == "all":
        # Ranking-derived rows are stored winner-first in the clean table.
        # Deterministically reverse half of them so evaluation cannot exploit
        # that storage convention. Reversing both the profiles and outcome is
        # likelihood-equivalent for an anti-symmetric Bradley--Terry model.
        ranking_indices = filtered.index[filtered["task_type"] == "ranking"]
        reverse = np.random.default_rng(42).random(len(ranking_indices)) < 0.5
        reverse_indices = ranking_indices[reverse]
        for attribute in attributes:
            first = f"candidate1_{attribute}"
            second = f"candidate2_{attribute}"
            saved = filtered.loc[reverse_indices, first].copy()
            filtered.loc[reverse_indices, first] = filtered.loc[
                reverse_indices, second
            ].to_numpy()
            filtered.loc[reverse_indices, second] = saved.to_numpy()
        filtered.loc[reverse_indices, "chosen_side"] = (
            3 - filtered.loc[reverse_indices, "chosen_side"].to_numpy(int)
        )
    if filtered.empty:
        raise ValueError(f"No complete comparison rows for scenario: {scenario}")
    if filtered["respondent_id"].nunique() < 2:
        raise ValueError("At least two respondents are required for held-out evaluation")
    return ChoiceDataset(
        scenario=scenario,
        condition=condition,
        label=definition["label"],
        attributes=attributes,
        frame=filtered,
        source_rows=source_rows,
        excluded_incomplete_rows=source_rows - len(filtered),
    )


def respondent_split(
    data: ChoiceDataset,
    test_fraction: float,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Return disjoint train/test masks after splitting by respondent."""
    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must lie strictly between 0 and 1")
    respondents = np.unique(data.respondent_ids)
    shuffled = np.random.default_rng(seed).permutation(respondents)
    test_count = max(1, round(test_fraction * len(shuffled)))
    if test_count == len(shuffled):
        test_count -= 1
    test_ids = set(shuffled[:test_count])
    test_mask = np.fromiter(
        (respondent in test_ids for respondent in data.respondent_ids),
        dtype=bool,
        count=len(data.frame),
    )
    train_mask = ~test_mask
    if set(data.respondent_ids[train_mask]) & set(data.respondent_ids[test_mask]):
        raise RuntimeError("Respondent leakage detected")
    return train_mask, test_mask
