"""Run cleaning, AMCE, sampling, structural models, and report generation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ca_analysis.amce import run as run_amce
from ca_analysis.amce_extensions import run as run_amce_extensions
from ca_analysis.cleaning import clean
from ca_analysis.dilemma import run as run_dilemma
from ca_analysis.descriptives import run as run_descriptives
from ca_analysis.flanigan_leximin import run_all_regimes
from ca_analysis.political_alignment import run as run_political_alignment
from ca_analysis.reporting import run as report_results
from ca_analysis.sampling import run as run_sampling
from ca_analysis.sampling_robustness import run_submission_grid
from ca_analysis.structural import run as run_structural
from ca_analysis.predictive_audit import run as run_predictive_audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sampling-repetitions", type=int, default=250)
    parser.add_argument("--model-splits", type=int, default=20)
    parser.add_argument(
        "--skip-cleaning", action="store_true",
        help="Use the bundled deidentified clean CSVs instead of requiring raw survey exports",
    )
    parser.add_argument(
        "--skip-leximin", action="store_true",
        help="Reuse bundled LEXIMIN outputs instead of recomputing them with SciPy",
    )
    parser.add_argument("--political-splits", type=int, default=1000)
    parser.add_argument("--robustness-exact-repetitions", type=int, default=15)
    parser.add_argument("--robustness-relaxed-repetitions", type=int, default=50)
    args = parser.parse_args()
    if args.skip_cleaning:
        print("[1/12] Using bundled deidentified clean data")
    else:
        print("[1/12] Cleaning data")
        manifest = clean()
        print(json.dumps(manifest["output_counts"], indent=2))
    print("[2/12] Describing samples")
    run_descriptives()
    print("[3/12] Estimating AMCEs")
    run_amce("all")
    print("[4/12] Estimating filtered and cross-value AMCEs")
    run_amce_extensions()
    print("[5/12] Analyzing party-versus-climate dilemmas")
    run_dilemma()
    if not args.skip_leximin:
        print("[6/12] Running released Flanigan LEXIMIN on the first-survey pool")
        run_all_regimes(
            repetitions=args.sampling_repetitions,
            condition="general_with_party", output_tag="first_survey",
        )
    else:
        print("[6/12] Reusing bundled LEXIMIN outputs")
    print("[7/12] Sampling uniform panels and aggregating the LEXIMIN comparison")
    run_sampling(
        repetitions=args.sampling_repetitions,
        condition="general_with_party", output_tag="first_survey",
    )
    print("[8/12] Running panel-size and tolerance robustness")
    run_submission_grid(
        exact_repetitions=args.robustness_exact_repetitions,
        relaxed_repetitions=args.robustness_relaxed_repetitions,
        condition="general_with_party", output_tag="first_survey",
    )
    print("[9/12] Fitting structural models")
    run_structural(split_count=args.model_splits)
    print("[10/12] Auditing direct-choice predictions")
    run_predictive_audit(split_count=args.model_splits)
    print("[11/12] Running repeated party/climate feature-set comparison")
    run_political_alignment(args.political_splits)
    print("[12/12] Rendering results report")
    report_results()
    print("Done: analysis/results/RESULTS.md")


if __name__ == "__main__":
    main()
