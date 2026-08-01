# De-identified analysis inputs

`participants.csv` contains one row per respondent and task environment.
`comparisons.csv` contains the direct choices and ranking-derived pairs.
`open_ended_responses.csv` contains the 261 non-empty Survey 2 responses and
their reviewed, pipe-separated multi-label codes. `open_ended_metadata.json`
records the question wording and blank-response count.

All platform identifiers, browser identifiers, timestamps, contact fields,
and raw metadata have been removed. The only linkage key is a study-specific
`respondent_NNNN` pseudonym. It links a respondent's rows within the released
analysis but cannot be used to recover a platform identity.

The file hashes, row counts, sample screens, and condition counts are recorded
in `manifest.json`. The analysis validates them before producing any result.
