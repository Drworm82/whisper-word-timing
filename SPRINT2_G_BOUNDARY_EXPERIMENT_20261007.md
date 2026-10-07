# Sprint 2 — G boundary experiment (20261007_123139)

## Objective

Determine whether the candidate gap parameter G can distinguish a speaker change from an internal pause in the same intervention.

## Human-audited cases

| Case | Approx. interval | Observed gap | Human label | Implication |
|---|---:|---:|---|---|
| A | 08:49–09:16 | ~4.2 s | SPEAKER_CHANGE | A gap of this size should close an utterance. |
| B | 10:38–10:57 | ~3.1 s | INTERNAL_PAUSE | A gap of this size occurs inside the same intervention and should not necessarily close it. |

The raw Whisper timeline around case B contains a gap of approximately 3.1 s between the committed spans ending around 646.1 s and resuming around 649.2 s. The same speaker continues after the pause.

## Result

The tested candidates are:

- G = 0.8 s
- G = 1.0 s
- G = 1.5 s
- G = 2.0 s
- G = 3.0 s

All five values are below the observed ~3.1 s internal pause in case B, so none can preserve that pause as part of one utterance.

Increasing G beyond ~3.1 s would risk merging case A, whose speaker-change gap is ~4.2 s.

Therefore the experiment does **not** identify an optimal G that solves both cases.

## Decision

Do not change the Sprint 2 grouping algorithm or introduce speaker/diarization logic.

Record this as a limitation of a single-gap temporal grouping heuristic:

> Gap duration alone is insufficient to distinguish an internal pause from a speaker change in these observed cases.

This is an evaluation finding, not evidence that the current implementation is defective.

## Next validation

Continue with:

1. premature-cut audit;
2. incorrect-merge audit;
3. duplicate audit;
4. independent question-rule ablation;
5. trigger latency;
6. final DONE criteria against the original Sprint 2 specification.

No production algorithm change is made by this experiment.
