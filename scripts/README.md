# Analysis source map

Run the workflow through the repository-level `Makefile`; do not execute files
in an arbitrary order. `run_all.py` is the authoritative ordering and
`ca_analysis/paper_validation.py` is the paper-value contract.

```text
scripts/
├── run_all.py
├── clean_outputs.py
├── requirements.txt
├── requirements-lock.txt
├── ca_analysis/
│   ├── validation.py             input and pseudonym audit
│   ├── duration_filtering.py      audited inclusive 2nd--98th percentile rule
│   ├── descriptives.py           sample composition
│   ├── open_ended.py             released coding aggregation
│   ├── amce.py                    primary mismatch AMCEs
│   ├── amce_extensions.py         filtered and value-specific AMCEs
│   ├── sampling.py                primary omitted-attribute comparison
│   ├── sampling_robustness.py     panel-size/tolerance grid
│   ├── flanigan_leximin.py        LEXIMIN adapter
│   ├── reporting.py               generated result index
│   ├── paper_validation.py        fail-closed paper alignment checks
│   └── vendor/                    exact released LEXIMIN source and license
├── figures/
│   └── appendix_amce.py           selected appendix AMCE figures
├── models/
│   ├── common/                    shared data, splits, and evaluation
│   ├── heuristics/                three interpretable baselines
│   ├── metrics/                   weighted L1 and weighted L2
│   ├── conditional_bt/            conditional Bradley--Terry
│   └── experiments/               comparison plot, ablation, consistency
└── tests/
```

All code reads from `data/` and writes only beneath `generated/`. No script
reads from the old exploratory analysis trees, the paper source directory, or
a confidential raw export. The only environment created by `make setup` is
`scripts/.venv/`, which is ignored and must not be committed.

`make resume-after-leximin` is a guarded recovery path for an interrupted
exact run. It starts at the robustness grid only after verifying that each
primary LEXIMIN regime contains all 250 requested panels and that the
prerequisite sampling and AMCE outputs exist. It is not used for a fresh run.

The Makefile pins `PYTHONHASHSEED=0` and numerical-library thread counts for
every analysis command. The LEXIMIN adapter records those controls and refuses
direct execution without the fixed hash seed because its feasible committee
decomposition can otherwise inherit process-dependent ordering.
