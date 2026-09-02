# Citizens' assembly surveys and analysis

This repository contains the survey application and the complete, public
reproduction workflow for the paper. The analysis starts from de-identified
tables, creates all paper-facing tables and figures in a disposable directory,
and fails if a generated value differs from the paper's reported result.

## Repository layout

```text
be/          Django survey backend
ui/          React/Vite survey interface
data/        De-identified analysis inputs only
scripts/     Analysis source, model implementations, tests, and environment files
generated/   Created by reproduction; ignored and removed before release
```

No raw survey export is included. `data/participants.csv` and
`data/comparisons.csv` use stable `respondent_NNNN` study pseudonyms.
`data/open_ended_responses.csv` uses separate `RNNN` response pseudonyms.
Prolific IDs, browser IDs, timestamps, contact fields, and platform metadata
are absent. `data/manifest.json` records hashes, row counts, screening counts,
and the de-identification contract; the workflow validates it before analysis.
The screening audit records the exact inclusive, linearly interpolated 2nd and
98th percentile duration cutoffs used after each survey's completeness checks:
1,151 Survey 1 respondents and 576 Survey 2 respondents remain. The shared
implementation of that percentile rule is retained in
`scripts/ca_analysis/duration_filtering.py`; raw timestamps are intentionally
excluded from the public release.

## Reproduce the paper

Python 3.9 or newer is required. From the repository root:

```bash
make setup
make reproduce
make test
```

`make reproduce` always removes an earlier `generated/` directory before it
runs. It then executes, in order:

1. input hashes, schemas, pseudonyms, row counts, and cross-task linkage;
2. sample descriptions and reviewed open-ended theme counts;
3. primary, filtered, and value-specific mismatch AMCE analyses;
4. the Survey 1 omitted-climate-concern experiment using the released LEXIMIN
   implementation, followed by the panel-size/tolerance robustness grid;
5. attribute match count, the focal-cue rule, the AMCE-ordered tree, weighted
   L1, weighted L2, and conditional Bradley--Terry on 20 shared
   respondent-held-out 85/15 splits;
6. both-cues feature ablations and participant-level consistency; and
7. a fail-closed audit of the values and figures reported in the paper.

The submitted settings are deterministic: seed `20260719`, 250 primary panels,
50 panels per exact, ±1-seat, and ±2-seat robustness cell, 20 predictive
splits, and 20,000 participant-bootstrap draws for ablation contrasts. The
Makefile additionally fixes Python hash ordering and numerical-library thread
counts; these settings make the non-unique solver basis and its serialized
committee ordering reproducible before the seeded panel draws.

Successful reproduction ends with `"status": "passed"` from the paper audit.
The generated files are organized as:

```text
generated/
├── figures/   paper-facing PNG/PDF figures
├── tables/    AMCE, sampling, descriptive, and consolidated model tables
├── models/    split metrics, parameters, ablations, and diagnostics by model
└── reports/   result index and machine-readable alignment audit
```

These files are evidence produced by the scripts, not source files. Remove
them after checking the run:

```bash
make clean
```

The exact LEXIMIN stage is intentionally the slowest part of the workflow. If
an exact run is interrupted only after all three primary 250-panel regimes
have finished, resume with `make resume-after-leximin`. The resume command
first checks the input manifest, all three LEXIMIN metadata files and panel
counts, the primary sampling summary, and the prerequisite AMCE outputs. It
refuses to continue from a smoke run or incomplete state. A normal clean
reproduction should always use `make reproduce`.

For a quick code-path check with deliberately reduced repetitions, run
`make smoke`. Smoke outputs are not paper results and do not pass through the
paper-value audit.

## Model source organization

The predictive code is grouped by model family rather than historical
experiments:

- `scripts/models/heuristics/`: match count, focal cue, AMCE-ordered tree;
- `scripts/models/metrics/`: weighted L1 and weighted L2 metric learners;
- `scripts/models/conditional_bt/`: conditional Bradley--Terry only;
- `scripts/models/experiments/`: shared comparisons, feature ablations, and
  consistency analyses; and
- `scripts/models/common/`: data loading, splits, and evaluation shared by all
  model families.

Exploratory models are intentionally not part of the paper workflow. Weighted
L2 differs from weighted L1 only for ordered attributes:
nominal mismatch distances are binary under both models, while normalized
ordinal gaps are squared for L2.

The vendored `scripts/ca_analysis/vendor/flanigan_stratification.py` is the
byte-verified source from the released Flanigan et al. replication repository
(commit `6ad2d5fb`) and remains under GPL-3.0; its license is included beside
the file. The local adapter maps its optimization interface to SciPy/HiGHS, so
no commercial solver or external checkout is needed.

## Survey application

The Django backend is in `be/` and the Vite frontend is in `ui/`. Their runtime
configuration is independent of the analysis environment. See `ui/README.md`
and the backend configuration under `be/` for application-development details.
