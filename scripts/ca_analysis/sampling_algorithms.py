"""Panel samplers used by the omitted-attribute experiment.

`sample_quota_panels` draws random feasible panels with SciPy's MILP solver for
the auxiliary panel-size/tolerance grid. It does not reproduce the LEXIMIN
distribution used in the primary analysis; see DESIGN.md.
"""

from __future__ import annotations

from collections import Counter

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp


def hamilton_targets(pool: list[dict], features: list[str], panel_size: int) -> dict[str, dict[str, int]]:
    """Hamilton-round marginal pool shares to integer seats per feature."""
    output: dict[str, dict[str, int]] = {}
    for feature in features:
        counts = Counter(person[feature] for person in pool)
        raw = {value: count * panel_size / len(pool) for value, count in counts.items()}
        seats = {value: int(np.floor(target)) for value, target in raw.items()}
        remainder = panel_size - sum(seats.values())
        order = sorted(raw, key=lambda value: (-(raw[value] - seats[value]), str(value)))
        for value in order[:remainder]:
            seats[value] += 1
        output[feature] = seats
    return output


def sample_quota_panels(
    pool: list[dict], features: list[str], panel_size: int, repetitions: int,
    rng: np.random.Generator, tolerance_seats: int = 1,
) -> tuple[list[list[str]], dict[str, dict[str, int]], list[float]]:
    """Draw randomized feasible panels under marginal quotas.

    Every category is constrained to its Hamilton target +/- `tolerance_seats`.
    A fresh continuous random objective selects different vertices of the
    feasible-panel polytope. Returned deviations permit an explicit quota audit.
    """
    ids = [person["respondent_id"] for person in pool]
    targets = hamilton_targets(pool, features, panel_size)
    rows, lower, upper = [], [], []
    rows.append(np.ones(len(pool), dtype=float))
    lower.append(panel_size)
    upper.append(panel_size)
    for feature in features:
        for value, target in sorted(targets[feature].items()):
            rows.append(np.array([person[feature] == value for person in pool], dtype=float))
            lower.append(max(0, target - tolerance_seats))
            upper.append(min(panel_size, target + tolerance_seats))
    constraint = LinearConstraint(np.vstack(rows), np.array(lower), np.array(upper))
    bounds = Bounds(np.zeros(len(pool)), np.ones(len(pool)))
    panels: list[list[str]] = []
    max_deviations: list[float] = []
    for _ in range(repetitions):
        result = milp(
            c=rng.random(len(pool)), integrality=np.ones(len(pool)), bounds=bounds,
            constraints=constraint, options={"time_limit": 20.0},
        )
        if not result.success or result.x is None:
            raise RuntimeError(f"Quota MILP failed: {result.message}")
        selected = np.flatnonzero(result.x > 0.5)
        panel = [ids[index] for index in selected]
        panels.append(panel)
        deviations = []
        for feature in features:
            counts = Counter(pool[index][feature] for index in selected)
            deviations.extend(abs(counts[value] - target) for value, target in targets[feature].items())
        max_deviations.append(float(max(deviations, default=0)))
    return panels, targets, max_deviations
