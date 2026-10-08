# Sprint 2 — Gap Census

Descriptive audit instrument for the utterance-boundary experiment.

It does not modify the detector, candidate G values, utterance grouping,
question detection, or gold labels.

## Fixed positive-gap bins

- <0.8s
- 0.8-1.0s
- 1.0-1.5s
- 1.5-2.0s
- 2.0-3.0s
- 3.0-4.0s
- >=4.0s

Positive bins are left-closed/right-open except the final bin.

Negative intervals are not treated as invalid data. They are explicitly
classified as OVERLAP, because consecutive committed segments can overlap
in time.

## Command

python .\\sprint2_gap_census.py --session 20261007_123139

Outputs:
- sprint2_gap_census_20261007_123139.csv
- sprint2_gap_census_summary_20261007_123139.json

The CSV contains every consecutive committed-segment interval, timestamps,
duration, kind, bin, and neighboring text. No manual labeling or sampling
occurs.
