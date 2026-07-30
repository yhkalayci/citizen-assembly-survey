"""Evaluate the large-margin weighted-L2 metric on shared respondent splits."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
BRADLEY_TERRY_DIR = HERE.parent
ANALYSIS_DIR = BRADLEY_TERRY_DIR.parent
sys.path.insert(0, str(ANALYSIS_DIR))
sys.path.insert(0, str(ANALYSIS_DIR / "src"))

from bradley_terry.data import SCENARIOS  # noqa: E402
from bradley_terry.large_margin_l1.run import (  # noqa: E402
    DEFAULT_MARGIN,
    DEFAULT_REGULARIZATION,
    DEFAULT_SEED,
    DEFAULT_SPLITS,
    DEFAULT_TEST_FRACTION,
    run_experiment as run_lp_experiment,
)
from bradley_terry.large_margin_l2.model import (  # noqa: E402
    build_l2_design,
    fit_large_margin_l2,
)


def run_experiment(
    comparisons_path: str | Path = ANALYSIS_DIR / "data" / "comparisons.csv",
    output_dir: str | Path = HERE / "results",
    scenarios: tuple[str, ...] = tuple(SCENARIOS),
    split_count: int = DEFAULT_SPLITS,
    test_fraction: float = DEFAULT_TEST_FRACTION,
    seed: int = DEFAULT_SEED,
    regularization_strength: float = DEFAULT_REGULARIZATION,
    margin: float = DEFAULT_MARGIN,
    max_iter: int = 3000,
) -> dict:
    """Fit and evaluate weighted L2 on the shared participant-held-out splits."""
    return run_lp_experiment(
        comparisons_path=comparisons_path,
        output_dir=output_dir,
        scenarios=scenarios,
        split_count=split_count,
        test_fraction=test_fraction,
        seed=seed,
        regularization_strength=regularization_strength,
        margin=margin,
        max_iter=max_iter,
        distance_power=2,
        model_name="large_margin_l2",
        design_builder=build_l2_design,
        model_fitter=fit_large_margin_l2,
    )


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
        "--scenarios",
        nargs="+",
        choices=list(SCENARIOS),
        default=list(SCENARIOS),
    )
    parser.add_argument("--splits", type=int, default=DEFAULT_SPLITS)
    parser.add_argument("--test-fraction", type=float, default=DEFAULT_TEST_FRACTION)
    parser.add_argument(
        "--regularization-strength",
        type=float,
        default=DEFAULT_REGULARIZATION,
    )
    parser.add_argument("--margin", type=float, default=DEFAULT_MARGIN)
    parser.add_argument("--max-iter", type=int, default=3000)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = _parse_args()
    result = run_experiment(
        comparisons_path=arguments.data,
        output_dir=arguments.output_dir,
        scenarios=tuple(arguments.scenarios),
        split_count=arguments.splits,
        test_fraction=arguments.test_fraction,
        regularization_strength=arguments.regularization_strength,
        margin=arguments.margin,
        max_iter=arguments.max_iter,
    )
    print(json.dumps(result, indent=2))
