# Sprint 2 — G=0.8 audit correction (20261007_123139)

## Audited boundary at ~465.778–466.598 s

The offline candidate CSV contains a separate segment:

- 465778–473178 ms: "Gracias."

For G=0.8, the preceding utterance ends at 465778 ms and the "Gracias." segment starts at 466598 ms, a gap of 820 ms, so G=0.8 separates them.

For G>=1.0, the same two committed spans are grouped into one utterance.

## Human audio review

The corresponding MP3 was reviewed manually. The same speaker continues through this point with only a light pause. The speaker does **not** say "Gracias." at this point.

Therefore this is not evidence of a genuine premature utterance boundary at G=0.8. It is an ASR/transcript artifact: the committed transcript contains a hallucinated "Gracias." segment.

## Decision

Do not use this boundary to select G.

This finding reinforces the Sprint 1 distinction between:

1. temporal grouping errors; and
2. upstream ASR hallucination/text artifacts.

The grouping logic cannot be evaluated as incorrect merely because it separates a hallucinated segment.

Next: continue the premature/merge audit using boundaries whose underlying speech content is confirmed by the reference audio.
