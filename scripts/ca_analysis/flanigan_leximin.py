"""Adapter for the exact Flanigan et al. LEXIMIN replication.

The byte-verified released implementation is vendored beside this module under
the GPL-3.0 license. This adapter supplies this study's schema conversion,
quota construction, open-source solver facade, sampling, and diagnostics.
"""

from __future__ import annotations

import importlib.util
import contextlib
import hashlib
import io
import json
import os
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from .config import DATA_DIR, DEMOGRAPHIC_ATTRIBUTES, TABLES_DIR, ensure_output_dirs
from .sampling_algorithms import hamilton_targets
from .scipy_solver_compat import module_facade


SEED = 20260719
IMPLEMENTATION_PATH = Path(__file__).resolve().parent / "vendor" / "flanigan_stratification.py"
IMPLEMENTATION_COMMIT = "6ad2d5fb2b22dc27d66b1d6e7c93c141967802de"
IMPLEMENTATION_SHA256 = "4a332af90c8fbdd4728ad590e7ec332751450d424f27ffa8ffd6d9013c3dc834"

REGIMES = {
    "demographic_quotas": list(DEMOGRAPHIC_ATTRIBUTES),
    "demographic_plus_party_quotas": list(DEMOGRAPHIC_ATTRIBUTES) + ["political_alignment"],
    "all_observed_quotas": list(DEMOGRAPHIC_ATTRIBUTES) + ["political_alignment", "climate_concern"],
}


def _load_replication():
    if not IMPLEMENTATION_PATH.exists():
        raise FileNotFoundError(f"Flanigan replication not found: {IMPLEMENTATION_PATH}")
    actual_hash = hashlib.sha256(IMPLEMENTATION_PATH.read_bytes()).hexdigest()
    if actual_hash != IMPLEMENTATION_SHA256:
        raise RuntimeError(
            "The Flanigan et al. source file differs from the audited revision: "
            f"expected {IMPLEMENTATION_SHA256}, found {actual_hash}."
        )
    spec = importlib.util.spec_from_file_location("flanigan_stratification_replication", IMPLEMENTATION_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot import {IMPLEMENTATION_PATH}")
    module = importlib.util.module_from_spec(spec)
    facade = module_facade()
    original_mip = sys.modules.get("mip")
    original_gurobipy = sys.modules.get("gurobipy")
    sys.modules["mip"] = facade
    sys.modules["gurobipy"] = facade
    try:
        spec.loader.exec_module(module)
    finally:
        if original_mip is None:
            sys.modules.pop("mip", None)
        else:
            sys.modules["mip"] = original_mip
        if original_gurobipy is None:
            sys.modules.pop("gurobipy", None)
        else:
            sys.modules["gurobipy"] = original_gurobipy
    module.debug = 0
    module.mip = facade
    module.grb = facade
    return module


def _solver_inputs(pool: list[dict], features: list[str], panel_size: int):
    targets = hamilton_targets(pool, features, panel_size)
    categories = {}
    for feature in features:
        counts = Counter(person[feature] for person in pool)
        categories[feature] = {
            value: {
                "min": max(0, target - 1), "max": min(panel_size, target + 1),
                "selected": 0, "remaining": counts[value],
            }
            for value, target in targets[feature].items()
        }
    people = {
        person["respondent_id"]: {feature: person[feature] for feature in features}
        for person in pool
    }
    columns = {person_id: {} for person_id in people}
    return targets, categories, people, columns


def _audit_distribution(
    committees,
    probabilities,
    people: dict[str, dict[str, str]],
    categories: dict[str, dict[str, dict[str, int]]],
    panel_size: int,
) -> dict:
    """Fail closed unless the released routine returns a valid quota distribution."""
    if len(committees) == 0 or len(committees) != len(probabilities):
        raise RuntimeError("LEXIMIN returned an empty or misaligned committee distribution")
    probs = np.asarray(probabilities, dtype=float)
    if not np.isfinite(probs).all() or (probs < -1e-12).any():
        raise RuntimeError("LEXIMIN returned invalid committee probabilities")
    if not np.isclose(probs.sum(), 1.0, atol=1e-9):
        raise RuntimeError(f"LEXIMIN probabilities sum to {probs.sum()}, not one")

    known_people = set(people)
    maximum_violation = 0
    for committee in committees:
        if len(committee) != panel_size or not set(committee) <= known_people:
            raise RuntimeError("LEXIMIN returned a panel with invalid size or member id")
        for feature, values in categories.items():
            counts = Counter(people[person_id][feature] for person_id in committee)
            for value, bounds in values.items():
                count = counts.get(value, 0)
                maximum_violation = max(
                    maximum_violation,
                    max(bounds["min"] - count, count - bounds["max"], 0),
                )
    if maximum_violation:
        raise RuntimeError(f"LEXIMIN returned a quota-violating panel: {maximum_violation}")
    return {
        "probabilities_sum": float(probs.sum()),
        "minimum_committee_probability": float(probs.min()),
        "maximum_committee_probability": float(probs.max()),
        "maximum_quota_violation_seats": int(maximum_violation),
        "all_supported_committees_feasible": True,
    }


def run(
    features: list[str] | None = None,
    panel_size: int = 40,
    repetitions: int = 250,
    regime: str = "demographic_plus_party_quotas",
    condition: str = "climate_with_party",
    output_tag: str | None = None,
) -> dict:
    """Fit exact LEXIMIN probabilities and sample panels from its distribution."""
    if os.environ.get("PYTHONHASHSEED") != "0":
        raise RuntimeError(
            "LEXIMIN requires PYTHONHASHSEED=0 for deterministic committee "
            "ordering. Run the workflow through the repository Makefile."
        )
    ensure_output_dirs()
    features = features or list(DEMOGRAPHIC_ATTRIBUTES) + ["political_alignment"]
    frame = pd.read_csv(DATA_DIR / "participants.csv", keep_default_na=False)
    required = list(dict.fromkeys(features + ["climate_concern"]))
    frame = frame[(frame["condition"] == condition) & (frame[required] != "").all(axis=1)]
    pool = frame[["respondent_id", *required]].to_dict("records")
    targets, categories, people, columns = _solver_inputs(pool, features, panel_size)
    replication = _load_replication()
    solver_console = io.StringIO()
    with contextlib.redirect_stdout(solver_console):
        committees, probabilities, output_lines = replication.find_distribution_leximin(
            categories, people, columns, panel_size, False, [],
        )
    ordered_distribution = sorted(
        zip(committees, probabilities), key=lambda item: tuple(sorted(item[0]))
    )
    committees = [committee for committee, _ in ordered_distribution]
    probabilities = [probability for _, probability in ordered_distribution]
    distribution_audit = _audit_distribution(
        committees, probabilities, people, categories, panel_size,
    )
    rng = np.random.default_rng(SEED)
    sampled_indices = rng.choice(len(committees), size=repetitions, p=np.asarray(probabilities))
    panels = [list(committees[index]) for index in sampled_indices]
    by_id = {person["respondent_id"]: person for person in pool}
    climate_counts = Counter(person["climate_concern"] for person in pool)
    climate_share = {value: count / len(pool) for value, count in climate_counts.items()}
    tv = []
    level_rows = []
    for repetition, panel in enumerate(panels):
        counts = Counter(by_id[person_id]["climate_concern"] for person_id in panel)
        tv.append(0.5 * sum(abs(counts.get(value, 0) / panel_size - share) for value, share in climate_share.items()))
        for value, share in climate_share.items():
            panel_share = counts.get(value, 0) / panel_size
            level_rows.append({
                "repetition": repetition,
                "climate_concern": value,
                "pool_share": share,
                "panel_share": panel_share,
                "signed_error": panel_share - share,
            })
    individual_probabilities = {
        person_id: sum(probability for committee, probability in zip(committees, probabilities) if person_id in committee)
        for person_id in people
    }
    tag = f"{output_tag}_" if output_tag else ""
    prefix = f"flanigan_leximin_{tag}{regime}"
    pd.DataFrame({
        "respondent_id": list(individual_probabilities),
        "selection_probability": list(individual_probabilities.values()),
    }).to_csv(TABLES_DIR / f"{prefix}_individual_probabilities.csv", index=False)
    pd.DataFrame({"repetition": range(repetitions), "total_variation": tv}).to_csv(
        TABLES_DIR / f"{prefix}_climate_tv.csv", index=False
    )
    pd.DataFrame(level_rows).to_csv(
        TABLES_DIR / f"{prefix}_climate_level_errors.csv", index=False
    )
    metadata = {
        "algorithm": "LEXIMIN",
        "regime": regime,
        "condition": condition,
        "output_tag": output_tag,
        "source_implementation": "scripts/ca_analysis/vendor/flanigan_stratification.py",
        "source_commit": IMPLEMENTATION_COMMIT,
        "source_sha256": hashlib.sha256(IMPLEMENTATION_PATH.read_bytes()).hexdigest(),
        "source_invocation": "find_distribution_leximin(categories, people, columns, panel_size, False, [])",
        "implementation_alignment": (
            "Byte-verified released LEXIMIN source invoked directly; its solver "
            "model surface is mapped to SciPy/HiGHS"
        ),
        "solver_backend": (
            "SciPy milp with HiGHS for committee programs; SciPy linprog "
            "interior-point/HiGHS for continuous programs"
        ),
        "python_hash_seed": os.environ["PYTHONHASHSEED"],
        "solver_thread_environment": {
            name: os.environ.get(name)
            for name in (
                "OPENBLAS_NUM_THREADS",
                "OMP_NUM_THREADS",
                "VECLIB_MAXIMUM_THREADS",
                "NUMEXPR_NUM_THREADS",
            )
        },
        "quota_input_provenance": (
            "Study-specific Hamilton-rounded observed-pool shares with lower and upper bounds of target +/- 1 seat"
        ),
        "household_constraints": False,
        "features": features, "panel_size": panel_size, "pool_size": len(pool),
        "quota_targets": targets, "supported_committees": len(committees),
        "sampled_panels": repetitions, "mean_climate_tv": float(np.mean(tv)),
        "median_climate_tv": float(np.median(tv)),
        "minimum_individual_probability": min(individual_probabilities.values()),
        "maximum_individual_probability": max(individual_probabilities.values()),
        "distribution_audit": distribution_audit,
        "solver_output_tail": output_lines[-20:],
        "console_output_tail": solver_console.getvalue().splitlines()[-20:],
    }
    (TABLES_DIR / f"{prefix}_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    return metadata


def run_all_regimes(
    panel_size: int = 40,
    repetitions: int = 250,
    condition: str = "climate_with_party",
    output_tag: str | None = None,
) -> dict[str, dict]:
    """Run the released LEXIMIN procedure for every primary quota schema."""
    return {
        regime: run(
            features, panel_size, repetitions, regime,
            condition=condition, output_tag=output_tag,
        )
        for regime, features in REGIMES.items()
    }
