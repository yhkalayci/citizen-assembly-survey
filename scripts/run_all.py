"""Reproduce every analysis and figure used by the paper from clean inputs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ca_analysis.amce import run as run_amce
from ca_analysis.amce_extensions import run as run_amce_extensions
from ca_analysis.descriptives import run as run_descriptives
from ca_analysis.flanigan_leximin import run_all_regimes
from ca_analysis.open_ended import run as run_open_ended
from ca_analysis.paper_validation import validate_paper_results
from ca_analysis.reporting import run as write_report
from ca_analysis.sampling import run as run_sampling
from ca_analysis.sampling_robustness import run_submission_grid
from ca_analysis.validation import validate as validate_inputs
from ca_analysis.config import TABLES_DIR
from clean_outputs import main as clean_outputs
from figures.appendix_amce import main as make_appendix_amce_figures
from models.conditional_bt.run import run_experiment as run_conditional_bt
from models.experiments.both_cues_ablation import run_experiment as run_ablation
from models.experiments.participant_consistency import (
    run_experiment as run_consistency,
)
from models.experiments.plot_model_comparison import main as make_model_figure
from models.heuristics.amce_ordered_tree.run import (
    run_experiment as run_amce_tree,
)
from models.heuristics.attribute_match_count.run import (
    run_experiment as run_match_count,
)
from models.heuristics.focal_cue.run import run_experiment as run_focal_cue
from models.metrics.weighted_l1.run import run_experiment as run_weighted_l1
from models.metrics.weighted_l2.run import run_experiment as run_weighted_l2


def _validate_resume_state() -> None:
    """Fail closed unless the expensive exact primary stage is complete."""
    regimes = (
        "demographic_quotas",
        "demographic_plus_party_quotas",
        "all_observed_quotas",
    )
    missing: list[Path] = []
    for regime in regimes:
        prefix = TABLES_DIR / f"flanigan_leximin_first_survey_{regime}"
        for suffix in ("_metadata.json", "_climate_tv.csv"):
            path = Path(f"{prefix}{suffix}")
            if not path.is_file():
                missing.append(path)
        metadata_path = Path(f"{prefix}_metadata.json")
        if metadata_path.is_file():
            metadata = json.loads(metadata_path.read_text())
            if (
                metadata.get("condition") != "general_with_party"
                or metadata.get("output_tag") != "first_survey"
                or metadata.get("panel_size") != 40
                or metadata.get("sampled_panels") != 250
                or metadata.get("python_hash_seed") != "0"
            ):
                raise RuntimeError(
                    f"Resume metadata is not the exact paper run: {metadata_path}"
                )
    required = (
        TABLES_DIR / "sampling_tv_summary_first_survey.csv",
        TABLES_DIR / "amce_primary_all.csv",
        TABLES_DIR / "amce_cross_value_effects.csv",
    )
    missing.extend(path for path in required if not path.is_file())
    if missing:
        formatted = "\n".join(f"- {path}" for path in missing)
        raise RuntimeError(
            "Cannot resume because required completed outputs are missing:\n"
            f"{formatted}\nRun `make reproduce` instead."
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Exercise every code path with reduced repetitions; not paper results.",
    )
    parser.add_argument(
        "--resume-after-leximin",
        action="store_true",
        help=(
            "Resume an interrupted exact run after validating that all three "
            "250-panel primary LEXIMIN regimes are complete."
        ),
    )
    arguments = parser.parse_args()

    if arguments.smoke and arguments.resume_after_leximin:
        parser.error("--smoke and --resume-after-leximin are mutually exclusive")

    if arguments.smoke:
        panel_repetitions = 2
        robustness_repetitions = 1
        splits = 2
        bootstrap_samples = 200
    else:
        panel_repetitions = 250
        robustness_repetitions = 50
        splits = 20
        bootstrap_samples = 20_000

    if arguments.resume_after_leximin:
        print("[resume] Validating completed exact LEXIMIN and primary outputs")
        print(json.dumps(validate_inputs(), indent=2))
        _validate_resume_state()
        make_appendix_amce_figures()
    else:
        print("[1/14] Removing old generated outputs")
        clean_outputs()
        print("[2/14] Validating de-identified release inputs")
        print(json.dumps(validate_inputs(), indent=2))
        print("[3/14] Describing the samples and open-ended responses")
        run_descriptives()
        run_open_ended()
        print("[4/14] Estimating primary mismatch AMCEs")
        run_amce("all")
        print("[5/14] Estimating filtered and value-specific AMCEs")
        run_amce_extensions()
        make_appendix_amce_figures()
        print("[6/14] Running released LEXIMIN on the Survey 1 pool")
        run_all_regimes(
            panel_size=40,
            repetitions=panel_repetitions,
            condition="general_with_party",
            output_tag="first_survey",
        )
        print("[7/14] Aggregating the primary omitted-concern comparison")
        run_sampling(
            panel_size=40,
            repetitions=panel_repetitions,
            condition="general_with_party",
            output_tag="first_survey",
        )
    print("[8/14] Running panel-size and quota-tolerance robustness")
    run_submission_grid(
        repetitions_per_cell=robustness_repetitions,
        condition="general_with_party",
        output_tag="first_survey",
    )
    print("[9/14] Evaluating the three heuristic baselines")
    run_match_count(split_count=splits)
    run_focal_cue(split_count=splits)
    run_amce_tree(split_count=splits)
    print("[10/14] Fitting weighted L1 and weighted L2 metrics")
    run_weighted_l1(split_count=splits)
    run_weighted_l2(split_count=splits)
    print("[11/14] Fitting conditional Bradley--Terry")
    run_conditional_bt(split_count=splits)
    make_model_figure()
    print("[12/14] Running both-cues feature ablations")
    run_ablation(
        split_count=splits,
        bootstrap_samples=bootstrap_samples,
    )
    print("[13/14] Computing participant-level predictive consistency")
    run_consistency(split_count=splits)
    write_report()
    if arguments.smoke:
        print("[14/14] Smoke run complete; paper-value audit skipped")
    else:
        print("[14/14] Auditing every paper-facing result")
        print(json.dumps(validate_paper_results(), indent=2))
    print("Done. Disposable outputs are under generated/.")


if __name__ == "__main__":
    main()
