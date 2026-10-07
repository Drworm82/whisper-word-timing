# Sprint 2 — Boundary audit log (20261007_123139)

## Purpose

Record human-reviewed gap cases from the reference MP3 before changing the utterance gap parameter G.

This is an **audit artifact**, not a sealed gold set. Approximate timings remain explicitly marked as approximate.

## Human-reviewed cases

| Case | Gap | Human finding | Boundary interpretation | Status |
|---|---:|---|---|---|
| A | 0.820 s | Same speaker continues; no spoken “Gracias.” | ASR hallucination/artifact, not a real utterance boundary | Exclude from G evaluation |
| B | ~2.58 s | Same speaker; thinking/pause | Internal pause | Confirmed premature split risk |
| C | 3.084 s | Same speaker; pause | Internal pause | Confirmed premature split risk |
| D | 3.162 s | Same speaker; pause | Internal pause | Confirmed premature split risk |
| E | 3.803 s | Same speaker; pause | Internal pause | Confirmed premature split risk |
| F | ~4.2 s | Speaker changes | Genuine speaker/intervention boundary | Confirmed boundary |

## Interpretation

The reviewed cases show that gap duration alone does not reliably distinguish an internal pause from a change of speaker.

In this session:

- internal pauses were observed at approximately 2.58 s, 3.084 s, 3.162 s and 3.803 s;
- a speaker change was observed at approximately 4.2 s;
- the 0.820 s case is an upstream ASR artifact rather than a valid grouping example.

Therefore, increasing G does not by itself solve boundary detection: a larger G could preserve some internal pauses while also increasing the risk of merging distinct speakers/interventions.

## Decision

1. Do **not** change the grouping algorithm based on this audit alone.
2. Do **not** treat the 0.820 s “Gracias.” case as a premature cut.
3. Keep these cases as human-reviewed evidence for the eventual boundary evaluation.
4. Before declaring a G value optimal, collect a reproducible boundary gold set with exact reference-audio timings and evaluate premature cuts and incorrect merges against that gold.
5. Keep the question detector evaluation separate from this boundary audit.

## Data status

- Session: `20261007_123139`
- Reference: 15-minute MP3 supplied for manual review.
- Review method: human listening against the recorded audio.
- This document is not a sealed test set.
- Approximate timings must be replaced by exact annotated boundaries before being used for quantitative scoring.
