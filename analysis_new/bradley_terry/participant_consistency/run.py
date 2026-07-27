"""Participant-level predictive consistency for Weighted L1 and Conditional BT.

For every shared participant-held-out split, this script counts how many of
each test respondent's choices are strictly predicted by each model. As in the
backup manuscript's consistency analysis, exact score ties count as
inconsistent. The script also computes the paper's half-credit tie accuracy and
audits it against the existing split-level result files.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
BRADLEY_TERRY_DIR = HERE.parent
ANALYSIS_DIR = BRADLEY_TERRY_DIR.parent
ROOT = ANALYSIS_DIR.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.data import (  # noqa: E402
    SCENARIOS,
    load_scenario,
    respondent_split,
)
from bradley_terry.large_margin_l1.model import (  # noqa: E402
    build_l1_design,
    fit_large_margin_l1,
)
from bradley_terry.model import (  # noqa: E402
    ConditionalBradleyTerryTrainer,
)


DEFAULT_SEED = 20260719
DEFAULT_TEST_FRACTION = 0.15
DEFAULT_SPLITS = 20
DEFAULT_L1_REGULARIZATION = 0.01
DEFAULT_L1_MARGIN = 1.0
DEFAULT_BT_C = 1.0

MODEL_ORDER = ("weighted_l1", "conditional_bt")
MODEL_LABELS = {
    "weighted_l1": "Weighted L1",
    "conditional_bt": "Conditional BT",
}
MODEL_COLORS = {
    "weighted_l1": "#0F766E",
    "conditional_bt": "#C2413B",
}
SCENARIO_ORDER = ("general", "climate", "climate_with_party")
SCENARIO_LABELS = {
    "general": "General Assembly",
    "climate": "Climate Assembly, concern only",
    "climate_with_party": "Climate Assembly, both cues",
}


def _correctness(
    outcomes: np.ndarray,
    scores: np.ndarray,
    tie_tolerance: float = 1e-12,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return strict correctness, half-tie correctness, and tie indicators."""
    y = np.asarray(outcomes, dtype=int)
    values = np.asarray(scores, dtype=float)
    if y.shape != values.shape or y.ndim != 1:
        raise ValueError("Outcomes and scores must be aligned vectors")
    if not np.isin(y, [0, 1]).all() or not np.isfinite(values).all():
        raise ValueError("Outcomes must be binary and scores finite")

    ties = np.isclose(values, 0.0, atol=tie_tolerance, rtol=0.0)
    strict = (
        ((values > 0.0) & (y == 1))
        | ((values < 0.0) & (y == 0))
    ).astype(int)
    symmetric = strict.astype(float)
    symmetric[ties] = 0.5
    return strict, symmetric, ties.astype(int)


def _participant_rows(
    *,
    scenario: str,
    condition: str,
    model: str,
    split: int,
    seed: int,
    respondent_ids: np.ndarray,
    outcomes: np.ndarray,
    scores: np.ndarray,
) -> pd.DataFrame:
    strict, symmetric, ties = _correctness(outcomes, scores)
    rows = pd.DataFrame(
        {
            "respondent_id": respondent_ids.astype(str),
            "strict_correct": strict,
            "symmetric_correct": symmetric,
            "tie": ties,
        }
    )
    grouped = rows.groupby("respondent_id", as_index=False).agg(
        choices=("strict_correct", "size"),
        strict_correct=("strict_correct", "sum"),
        symmetric_correct=("symmetric_correct", "sum"),
        ties=("tie", "sum"),
    )
    grouped.insert(0, "seed", seed)
    grouped.insert(0, "split", split)
    grouped.insert(0, "model", model)
    grouped.insert(0, "condition", condition)
    grouped.insert(0, "scenario", scenario)
    grouped["strict_accuracy"] = (
        grouped["strict_correct"] / grouped["choices"]
    )
    grouped["symmetric_accuracy"] = (
        grouped["symmetric_correct"] / grouped["choices"]
    )
    return grouped


def _distribution(per_respondent: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    split_rows: list[dict] = []
    keys = ["scenario", "condition", "model", "split", "seed"]
    for key, part in per_respondent.groupby(keys, sort=False):
        choices = part["choices"].unique()
        if len(choices) != 1:
            raise RuntimeError(f"Unequal choice counts within split: {key}")
        n_choices = int(choices[0])
        counts = part["strict_correct"].value_counts()
        for correct_count in range(n_choices + 1):
            participant_count = int(counts.get(correct_count, 0))
            split_rows.append(
                {
                    **dict(zip(keys, key)),
                    "choices": n_choices,
                    "correct_count": correct_count,
                    "participant_count": participant_count,
                    "participant_share": participant_count / len(part),
                }
            )
    split_distribution = pd.DataFrame(split_rows)
    summary = (
        split_distribution.groupby(
            ["scenario", "condition", "model", "choices", "correct_count"],
            as_index=False,
            sort=False,
        )
        .agg(
            mean_participant_share=("participant_share", "mean"),
            sd_participant_share=("participant_share", "std"),
            mean_participant_count=("participant_count", "mean"),
        )
    )
    return split_distribution, summary


def _split_summary(per_respondent: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows: list[dict] = []
    keys = ["scenario", "condition", "model", "split", "seed"]
    for key, part in per_respondent.groupby(keys, sort=False):
        strict_correct = part["strict_correct"].to_numpy(float)
        symmetric_correct = part["symmetric_correct"].to_numpy(float)
        choices = part["choices"].to_numpy(float)
        rows.append(
            {
                **dict(zip(keys, key)),
                "respondents": len(part),
                "choices_per_respondent": int(part["choices"].iloc[0]),
                "strict_accuracy": float(strict_correct.sum() / choices.sum()),
                "symmetric_accuracy": float(
                    symmetric_correct.sum() / choices.sum()
                ),
                "tie_share": float(part["ties"].sum() / choices.sum()),
                "majority_correct_share": float(
                    np.mean(strict_correct > choices / 2)
                ),
                "at_least_80pct_correct_share": float(
                    np.mean(strict_correct / choices >= 0.8)
                ),
                "perfect_share": float(np.mean(strict_correct == choices)),
            }
        )
    split_summary = pd.DataFrame(rows)
    summary = (
        split_summary.groupby(
            ["scenario", "condition", "model"],
            as_index=False,
            sort=False,
        )
        .agg(
            respondents_per_split=("respondents", "first"),
            choices_per_respondent=("choices_per_respondent", "first"),
            mean_strict_accuracy=("strict_accuracy", "mean"),
            sd_strict_accuracy=("strict_accuracy", "std"),
            mean_symmetric_accuracy=("symmetric_accuracy", "mean"),
            sd_symmetric_accuracy=("symmetric_accuracy", "std"),
            mean_tie_share=("tie_share", "mean"),
            mean_majority_correct_share=("majority_correct_share", "mean"),
            sd_majority_correct_share=("majority_correct_share", "std"),
            mean_at_least_80pct_correct_share=(
                "at_least_80pct_correct_share",
                "mean",
            ),
            sd_at_least_80pct_correct_share=(
                "at_least_80pct_correct_share",
                "std",
            ),
            mean_perfect_share=("perfect_share", "mean"),
            sd_perfect_share=("perfect_share", "std"),
        )
    )
    return split_summary, summary


def _audit_existing_results(split_summary: pd.DataFrame) -> pd.DataFrame:
    expected_paths = {
        "weighted_l1": (
            BRADLEY_TERRY_DIR
            / "large_margin_l1"
            / "results"
            / "split_metrics.csv"
        ),
        "conditional_bt": (
            BRADLEY_TERRY_DIR / "results" / "split_metrics.csv"
        ),
    }
    audit_rows: list[dict] = []
    for model, path in expected_paths.items():
        expected = pd.read_csv(path)[
            ["scenario", "split", "seed", "test_accuracy"]
        ]
        observed = split_summary[split_summary["model"] == model][
            ["scenario", "split", "seed", "symmetric_accuracy"]
        ]
        merged = expected.merge(
            observed,
            on=["scenario", "split", "seed"],
            how="outer",
            validate="one_to_one",
            indicator=True,
        )
        if not merged["_merge"].eq("both").all():
            raise RuntimeError(f"Consistency audit split mismatch for {model}")
        merged["absolute_difference"] = np.abs(
            merged["test_accuracy"] - merged["symmetric_accuracy"]
        )
        if float(merged["absolute_difference"].max()) > 1e-12:
            raise RuntimeError(
                f"Recomputed consistency does not reproduce {model} accuracy"
            )
        for row in merged.to_dict("records"):
            audit_rows.append(
                {
                    "model": model,
                    "scenario": row["scenario"],
                    "split": row["split"],
                    "seed": row["seed"],
                    "reported_test_accuracy": row["test_accuracy"],
                    "recomputed_test_accuracy": row["symmetric_accuracy"],
                    "absolute_difference": row["absolute_difference"],
                }
            )
    return pd.DataFrame(audit_rows)


def _plot_distribution(
    distribution: pd.DataFrame,
    output_path: Path,
) -> None:
    plt.rcParams.update(
        {
            "font.size": 8.5,
            "axes.labelsize": 9,
            "axes.titlesize": 9.5,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
        }
    )
    figure, axes = plt.subplots(
        1,
        len(SCENARIO_ORDER),
        figsize=(10.4, 3.0),
        sharey=True,
    )
    width = 0.36
    for axis, scenario in zip(axes, SCENARIO_ORDER):
        scenario_data = distribution[distribution["scenario"] == scenario]
        choices = scenario_data["choices"].unique()
        if len(choices) != 1:
            raise RuntimeError(f"Unexpected choice counts for {scenario}")
        n_choices = int(choices[0])
        x = np.arange(n_choices + 1)
        for model_index, model in enumerate(MODEL_ORDER):
            model_data = (
                scenario_data[scenario_data["model"] == model]
                .set_index("correct_count")
                .reindex(x)
            )
            if model_data["mean_participant_share"].isna().any():
                raise RuntimeError(
                    f"Missing distribution cells for {scenario}, {model}"
                )
            offset = (model_index - 0.5) * width
            axis.bar(
                x + offset,
                100 * model_data["mean_participant_share"].to_numpy(),
                yerr=100 * model_data["sd_participant_share"].to_numpy(),
                width=width,
                color=MODEL_COLORS[model],
                alpha=0.86,
                edgecolor="white",
                linewidth=0.7,
                capsize=1.8,
                label=MODEL_LABELS[model],
                zorder=2,
            )
        axis.set_title(SCENARIO_LABELS[scenario], weight="bold", pad=7)
        axis.set_xticks(x)
        axis.set_xlabel(f"Correct choices per respondent (out of {n_choices})")
        axis.grid(axis="y", color="#D1D5DB", linewidth=0.7, alpha=0.7)
        axis.set_axisbelow(True)
        axis.spines[["top", "right"]].set_visible(False)
        axis.tick_params(axis="x", length=0)
    axes[0].set_ylabel("Test respondents (%)")
    axes[0].legend(frameon=False, loc="upper left")
    figure.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    for extension in ("png", "pdf"):
        figure.savefig(
            output_path.with_suffix(f".{extension}"),
            dpi=300,
            bbox_inches="tight",
        )
    plt.close(figure)


def _write_results(summary: pd.DataFrame, path: Path) -> None:
    lines = [
        "# Participant-level predictive consistency",
        "",
        (
            "For each test respondent and split, consistency is the number of "
            "choices for which the model strictly favors the observed choice. "
            "Following the backup manuscript, exact score ties count as "
            "inconsistent."
        ),
        "",
        (
            "| Scenario | Model | Strict accuracy | Majority correct | "
            "At least 80% correct | Perfect |"
        ),
        "|---|---|---:|---:|---:|---:|",
    ]
    ordered = summary.assign(
        scenario_order=summary["scenario"].map(
            {value: index for index, value in enumerate(SCENARIO_ORDER)}
        ),
        model_order=summary["model"].map(
            {value: index for index, value in enumerate(MODEL_ORDER)}
        ),
    ).sort_values(["scenario_order", "model_order"])
    for row in ordered.to_dict("records"):
        lines.append(
            f"| {SCENARIO_LABELS[row['scenario']]} | "
            f"{MODEL_LABELS[row['model']]} | "
            f"{row['mean_strict_accuracy']:.3f} | "
            f"{row['mean_majority_correct_share']:.3f} | "
            f"{row['mean_at_least_80pct_correct_share']:.3f} | "
            f"{row['mean_perfect_share']:.3f} |"
        )
    lines.extend(
        [
            "",
            (
                "The half-credit-tie accuracy recomputed from these predictions "
                "matches every split-level accuracy in the existing model "
                "result files to numerical precision."
            ),
            "",
        ]
    )
    path.write_text("\n".join(lines))


def run_experiment(
    comparisons_path: str | Path = ANALYSIS_DIR / "data" / "comparisons.csv",
    output_dir: str | Path = HERE / "results",
    paper_figure_dir: str | Path = ROOT / "aaai" / "figures",
    scenarios: tuple[str, ...] = tuple(SCENARIO_ORDER),
    split_count: int = DEFAULT_SPLITS,
    test_fraction: float = DEFAULT_TEST_FRACTION,
    seed: int = DEFAULT_SEED,
) -> dict:
    """Fit both models on shared splits and write consistency outputs."""
    participant_results: list[pd.DataFrame] = []
    scenario_metadata: dict[str, dict] = {}

    for scenario in scenarios:
        data = load_scenario(comparisons_path, scenario, task_scope="direct")
        participant, candidate_1, candidate_2, outcomes = data.profiles()
        l1_design = build_l1_design(
            participant,
            candidate_1,
            candidate_2,
            data.attributes,
        )
        category_profiles = pd.concat(
            [participant, candidate_1, candidate_2],
            ignore_index=True,
        )
        choice_counts = pd.Series(data.respondent_ids).value_counts()
        if choice_counts.nunique() != 1:
            raise RuntimeError(
                f"Respondents have unequal direct-choice counts in {scenario}"
            )
        scenario_metadata[scenario] = {
            "condition": data.condition,
            "label": data.label,
            "rows": len(data.frame),
            "respondents": int(np.unique(data.respondent_ids).size),
            "choices_per_respondent": int(choice_counts.iloc[0]),
            "attributes": list(data.attributes),
        }

        for split in range(split_count):
            split_seed = seed + split
            train_mask, test_mask = respondent_split(
                data,
                test_fraction=test_fraction,
                seed=split_seed,
            )
            l1_predictor = fit_large_margin_l1(
                l1_design,
                outcomes,
                training_mask=train_mask,
                regularization_strength=DEFAULT_L1_REGULARIZATION,
                margin=DEFAULT_L1_MARGIN,
            )
            l1_scores = l1_predictor.decision_function(l1_design)[test_mask]

            p_train, c1_train, c2_train, y_train = data.profiles(train_mask)
            bt_predictor = ConditionalBradleyTerryTrainer(
                attributes=data.attributes,
                interaction_mode="same_attribute",
                regularization_c=DEFAULT_BT_C,
            ).fit(
                p_train,
                c1_train,
                c2_train,
                y_train,
                category_profiles=category_profiles,
            )
            p_test, c1_test, c2_test, y_test = data.profiles(test_mask)
            bt_scores = bt_predictor.decision_function(
                p_test,
                c1_test,
                c2_test,
            )
            if not np.array_equal(outcomes[test_mask], y_test):
                raise RuntimeError("Test outcomes lost alignment")

            for model, scores in (
                ("weighted_l1", l1_scores),
                ("conditional_bt", bt_scores),
            ):
                participant_results.append(
                    _participant_rows(
                        scenario=scenario,
                        condition=data.condition,
                        model=model,
                        split=split,
                        seed=split_seed,
                        respondent_ids=data.respondent_ids[test_mask],
                        outcomes=y_test,
                        scores=scores,
                    )
                )

    per_respondent = pd.concat(participant_results, ignore_index=True)
    split_distribution, distribution = _distribution(per_respondent)
    split_summary, summary = _split_summary(per_respondent)
    audit = _audit_existing_results(split_summary)

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    per_respondent.to_csv(destination / "per_respondent.csv", index=False)
    split_distribution.to_csv(
        destination / "distribution_by_split.csv",
        index=False,
    )
    distribution.to_csv(destination / "distribution_summary.csv", index=False)
    split_summary.to_csv(destination / "split_summary.csv", index=False)
    summary.to_csv(destination / "summary.csv", index=False)
    audit.to_csv(destination / "accuracy_audit.csv", index=False)
    _write_results(summary, destination / "RESULTS.md")

    analysis_figure = destination / "participant_consistency"
    paper_figure = Path(paper_figure_dir) / "appendix_participant_consistency"
    _plot_distribution(distribution, analysis_figure)
    _plot_distribution(distribution, paper_figure)

    metadata = {
        "models": {
            "weighted_l1": {
                "regularization_strength": DEFAULT_L1_REGULARIZATION,
                "margin": DEFAULT_L1_MARGIN,
            },
            "conditional_bt": {
                "interaction_mode": "same_attribute",
                "regularization_c": DEFAULT_BT_C,
            },
        },
        "task_scope": "direct",
        "split_unit": "respondent",
        "splits": split_count,
        "test_fraction": test_fraction,
        "seed": seed,
        "strict_consistency": (
            "number of test choices whose signed model score strictly favors "
            "the observed choice; exact score ties count as inconsistent"
        ),
        "accuracy_audit": (
            "the same row predictions with half credit for exact ties reproduce "
            "the existing reported test accuracies"
        ),
        "scenarios": scenario_metadata,
    }
    (destination / "metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )
    return {
        "output_dir": str(destination.resolve()),
        "summary": summary.to_dict("records"),
        "max_accuracy_audit_difference": float(
            audit["absolute_difference"].max()
        ),
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        type=Path,
        default=ANALYSIS_DIR / "data" / "comparisons.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=HERE / "results",
    )
    parser.add_argument(
        "--paper-figure-dir",
        type=Path,
        default=ROOT / "aaai" / "figures",
    )
    parser.add_argument(
        "--scenarios",
        nargs="+",
        choices=list(SCENARIOS),
        default=list(SCENARIO_ORDER),
    )
    parser.add_argument("--splits", type=int, default=DEFAULT_SPLITS)
    parser.add_argument("--test-fraction", type=float, default=DEFAULT_TEST_FRACTION)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = _parse_args()
    result = run_experiment(
        comparisons_path=arguments.data,
        output_dir=arguments.output_dir,
        paper_figure_dir=arguments.paper_figure_dir,
        scenarios=tuple(arguments.scenarios),
        split_count=arguments.splits,
        test_fraction=arguments.test_fraction,
        seed=arguments.seed,
    )
    print(json.dumps(result, indent=2))
