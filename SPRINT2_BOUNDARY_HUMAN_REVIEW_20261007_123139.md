# Sprint 2 — Human boundary review (20261007_123139)

## Purpose

Record the human listening results for selected gaps in the 15-minute reference audio. These observations are evidence for the boundary audit; they are not yet a sealed quantitative gold set.

## Reviewed cases

| Case | Gap / approximate interval | Human finding | Interpretation |
|---|---:|---|---|
| 1 | 46.244–50.047 s (3.803 s) | Same interlocutor | Internal pause |
| 2 | ~2.58 s | Same interlocutor | Internal pause |
| 3 | 3.084 s | Same interlocutor | Internal pause |
| 4 | ~3.162 s | Same interlocutor | Internal pause |
| 5 | ~4.2 s | Interlocutor changes | Real intervention boundary |
| 6 | ~3.2 s | Same interlocutor | Internal pause |

## Observed boundary range

In the reviewed sample:

- confirmed internal pauses include gaps of approximately 2.58 s, 3.084 s, 3.162 s, 3.2 s and 3.803 s;
- a confirmed speaker/intervention change was observed at approximately 4.2 s.

This is evidence that gap duration alone is insufficient to determine whether a boundary is a true intervention boundary.

## Methodological status

- Session: `20261007_123139`
- Source: supplied 15-minute reference MP3.
- Review method: manual listening.
- These cases are **human-reviewed observations**, not a sealed test set.
- Approximate gaps must be tied to exact reference-audio timestamps before quantitative boundary metrics are computed.
- The cases must not be used to claim that any particular G value is optimal without evaluating the complete annotated set.

## Decision

Do not modify the grouping algorithm from these observations alone.

Next quantitative step: construct exact boundary annotations from the reference audio and evaluate each candidate G against the same human reference using premature-cut and incorrect-merge metrics.
