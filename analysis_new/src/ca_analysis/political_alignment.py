"""Compare party/climate feature sets on paired respondent-held-out splits."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy.stats import t

from .config import DATA_DIR, DEMOGRAPHIC_ATTRIBUTES, FIGURES_DIR, TABLES_DIR, ensure_output_dirs
from .structural import (
    SEED, accuracy_details, build_choice_data, fit_weighted, respondent_splits, scores,
)


FEATURE_SETS = {
    "demographics_plus_party": [*DEMOGRAPHIC_ATTRIBUTES, "political_alignment"],
    "demographics_plus_climate": [*DEMOGRAPHIC_ATTRIBUTES, "climate_concern"],
    "all_attributes": [*DEMOGRAPHIC_ATTRIBUTES, "political_alignment", "climate_concern"],
}

MODEL_LABELS = {
    "demographics_plus_party": "Demographics + political alignment",
    "demographics_plus_climate": "Demographics + climate concern",
    "all_attributes": "All attributes",
}


def _comparison_summary(
    results: pd.DataFrame, first: str, second: str, test_train_ratio: float,
) -> dict:
    """Paired split comparison with corrected repeated-holdout inference."""
    difference = results[f"{first}_accuracy"] - results[f"{second}_accuracy"]
    tolerance = 1e-12
    count = int(difference.notna().sum())
    mean = float(difference.mean())
    standard_deviation = float(difference.std(ddof=1))
    # Nadeau-Bengio corrected resampled t standard error. The usual paired
    # split t-test treats overlapping train/test samples as independent and is
    # severely anti-conservative when hundreds of splits reuse the same people.
    corrected_standard_error = float(
        np.sqrt((1 / count + test_train_ratio) * standard_deviation ** 2)
    )
    critical_value = float(t.ppf(0.975, df=count - 1))
    statistic = mean / corrected_standard_error if corrected_standard_error else np.nan
    p_value = float(2 * t.sf(abs(statistic), df=count - 1)) if np.isfinite(statistic) else np.nan
    ci_low = mean - critical_value * corrected_standard_error
    ci_high = mean + critical_value * corrected_standard_error
    if ci_low > 0:
        conclusion = "first_better"
    elif ci_high < 0:
        conclusion = "second_better"
    else:
        conclusion = "not_significantly_different"
    return {
        "contrast": f"{first}_minus_{second}",
        "first_model": first,
        "second_model": second,
        "mean_difference": mean,
        "median_difference": float(difference.median()),
        "standard_deviation": standard_deviation,
        "corrected_standard_error": corrected_standard_error,
        "corrected_t_statistic": float(statistic),
        "corrected_95_percent_ci_low": float(ci_low),
        "corrected_95_percent_ci_high": float(ci_high),
        "two_sided_p_value": p_value,
        "alpha": 0.05,
        "reject_equal_accuracy": bool(p_value < 0.05),
        "conclusion": conclusion,
        "first_better": int((difference > tolerance).sum()),
        "ties": int((difference.abs() <= tolerance).sum()),
        "second_better": int((difference < -tolerance).sum()),
        "first_better_share": float((difference > tolerance).mean()),
        "empirical_2_5_percentile": float(difference.quantile(0.025)),
        "empirical_97_5_percentile": float(difference.quantile(0.975)),
    }


def _mean_accuracy_summary(values: pd.Series) -> dict:
    """Summarize the mean and its Monte Carlo interval across repeated splits."""
    count = int(values.notna().sum())
    mean = float(values.mean())
    standard_deviation = float(values.std(ddof=1))
    standard_error = standard_deviation / np.sqrt(count)
    critical_value = float(t.ppf(0.975, df=count - 1))
    return {
        "mean": mean,
        "standard_deviation": standard_deviation,
        "standard_error": float(standard_error),
        "ci_95_low": float(mean - critical_value * standard_error),
        "ci_95_high": float(mean + critical_value * standard_error),
    }


def _write_markdown(summary: dict) -> None:
    accuracies = summary["mean_accuracy_summary"]
    split_count = summary["splits"]

    def p_text(value: float) -> str:
        return "<0.001" if value < 0.001 else f"{value:.3f}"

    comparison_rows = []
    conclusions = []
    for comparison in summary["paired_comparisons"]:
        first = MODEL_LABELS[comparison["first_model"]]
        second = MODEL_LABELS[comparison["second_model"]]
        result = {
            "first_better": f"The {first} model significantly outperforms {second}",
            "second_better": f"The {second} model significantly outperforms {first}",
            "not_significantly_different": f"No significant accuracy difference between {first} and {second}",
        }[comparison["conclusion"]]
        conclusions.append(f"- {result} at the 5% level (two-sided corrected test).")
        comparison_rows.append(
            f"| {first} − {second} | "
            f"{comparison['first_better']}/{comparison['ties']}/{comparison['second_better']} | "
            f"{comparison['mean_difference']:+.4f} | "
            f"[{comparison['corrected_95_percent_ci_low']:+.4f}, {comparison['corrected_95_percent_ci_high']:+.4f}] | "
            f"{p_text(comparison['two_sided_p_value'])} |"
        )
    lines = [
        "# Party and climate-concern metric comparison", "",
        f"The joint climate condition was evaluated over {split_count:,} identical respondent-level 85/15 train/test splits. Every model uses the seven demographic attributes; the models differ only in whether they add political alignment, climate concern, or both.", "",
        "| Model | Mean held-out accuracy | 95% CI for mean |",
        "|---|---:|---:|",
        f"| Demographics + political alignment | {accuracies['demographics_plus_party']['mean']:.4f} | [{accuracies['demographics_plus_party']['ci_95_low']:.4f}, {accuracies['demographics_plus_party']['ci_95_high']:.4f}] |",
        f"| Demographics + climate concern | {accuracies['demographics_plus_climate']['mean']:.4f} | [{accuracies['demographics_plus_climate']['ci_95_low']:.4f}, {accuracies['demographics_plus_climate']['ci_95_high']:.4f}] |",
        f"| All attributes | **{accuracies['all_attributes']['mean']:.4f}** | **[{accuracies['all_attributes']['ci_95_low']:.4f}, {accuracies['all_attributes']['ci_95_high']:.4f}]** |", "",
        f"The intervals are t-based Monte Carlo confidence intervals for the mean over the {split_count:,} sampled splits. Because splits reuse respondents, they quantify train/test-split uncertainty within this dataset rather than population uncertainty.", "",
        "## Head-to-head paired comparisons", "",
        "Win/tie/loss counts refer to the first model in each row.", "",
        "| Accuracy contrast | Wins/ties/losses | Mean difference | Corrected 95% CI | Two-sided p |",
        "|---|---:|---:|---:|---:|",
        *comparison_rows, "",
        "## 95% confidence conclusions", "",
        *conclusions, "",
        "The hypothesis tests use the Nadeau–Bengio corrected repeated-holdout t test, with null hypothesis of equal mean held-out accuracy and α=0.05. The correction uses the observed test/train respondent ratio and avoids treating the heavily overlapping splits as independent.", "",
        f"All {split_count:,} splits reuse the same {summary['respondents']} respondents. Tests compare predictive algorithms within this dataset and do not establish population-level effects.", "",
    ]
    (FIGURES_DIR / "party_climate_metric_summary.md").write_text("\n".join(lines))


def run(split_count: int = 1000) -> dict:
    ensure_output_dirs()
    comparisons = pd.read_csv(DATA_DIR / "comparisons.csv", keep_default_na=False)
    condition = "climate_with_party"
    datasets = {
        name: build_choice_data(comparisons, condition, features)
        for name, features in FEATURE_SETS.items()
    }
    base = datasets["all_attributes"]
    for name, data in datasets.items():
        if not np.array_equal(base.respondent_ids, data.respondent_ids):
            raise RuntimeError(f"Paired rows differ for feature set: {name}")

    rows = []
    for split, train_mask, test_mask in respondent_splits(base, split_count):
        row = {"split": split, "seed": SEED + split}
        for name, data in datasets.items():
            weights = fit_weighted(data, train_mask)
            _, respondent_accuracy, test_respondents = accuracy_details(
                data, scores(data, "weighted", weights), test_mask
            )
            row[f"{name}_accuracy"] = respondent_accuracy
            row[f"{name}_weights"] = "|".join(f"{value:.8f}" for value in weights)
        row["test_respondents"] = test_respondents
        rows.append(row)
    results = pd.DataFrame(rows)
    mean_accuracies = {
        name: float(results[f"{name}_accuracy"].mean()) for name in FEATURE_SETS
    }
    mean_accuracy_summary = {
        name: _mean_accuracy_summary(results[f"{name}_accuracy"])
        for name in FEATURE_SETS
    }
    respondents = int(np.unique(base.respondent_ids).size)
    test_respondents = int(results["test_respondents"].iloc[0])
    train_respondents = respondents - test_respondents
    test_train_ratio = test_respondents / train_respondents
    paired = [
        _comparison_summary(results, "all_attributes", "demographics_plus_party", test_train_ratio),
        _comparison_summary(results, "all_attributes", "demographics_plus_climate", test_train_ratio),
        _comparison_summary(results, "demographics_plus_party", "demographics_plus_climate", test_train_ratio),
    ]
    accuracy_columns = [f"{name}_accuracy" for name in FEATURE_SETS]
    maximum = results[accuracy_columns].max(axis=1)
    best_counts = {
        name: int(np.isclose(results[f"{name}_accuracy"], maximum).sum())
        for name in FEATURE_SETS
    }
    summary = {
        "condition": condition,
        "model": "nonnegative weighted order-aware metric",
        "feature_sets": FEATURE_SETS,
        "split_unit": "respondent",
        "splits": split_count,
        "test_fraction": 0.15,
        "respondents": respondents,
        "train_respondents_per_split": train_respondents,
        "test_respondents_per_split": test_respondents,
        "test_train_ratio": test_train_ratio,
        "mean_accuracies": mean_accuracies,
        "mean_accuracy_summary": mean_accuracy_summary,
        "best_or_tied_for_best_counts": best_counts,
        "paired_comparisons": paired,
        "interpretation": (
            "Repeated splits overlap. Pairwise hypothesis tests use the corrected "
            "repeated-holdout t test; inference remains conditional on this dataset."
        ),
    }
    results.to_csv(TABLES_DIR / "party_climate_models_1000_split_results.csv", index=False)
    (TABLES_DIR / "party_climate_models_1000_split_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n"
    )
    _write_markdown(summary)
    return summary
