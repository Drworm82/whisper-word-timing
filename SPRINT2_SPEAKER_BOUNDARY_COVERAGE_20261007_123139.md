# Sprint 2 — Speaker Boundary Coverage Audit

Session: `20261007_123139`

## Purpose

Document the comparison between real speaker transitions in the audio and the segment boundaries available to the Sprint 2 gap/grouping logic.

This audit does **not** change the grouping algorithm or select a value of `G`.

## Human-confirmed speaker transitions

The audio was reviewed by the user and the following real transitions were established:

| Transition | Approx. audio time | Description |
|---|---:|---|
| H1 → H2 | ~02:00 | Second speaker begins |
| H2 → H1 | ~08:57 | First speaker resumes briefly |
| H1 → H3 | ~09:11 | Third speaker begins and continues to the end of the 15-minute audio |

These times are audio observations, not Whisper segment timestamps.

## Comparison with Sprint 2 input segments

### H1 → H2 (~02:00)

The Sprint 2 segment data contains:

- previous segment: 89.056–104.752 s
- next segment: 119.208–134.774 s
- positive gap: 14.456 s

Therefore a segment gap exists around this speaker transition.

For every tested `G` in {0.8, 1.0, 1.5, 2.0, 3.0}, the gap is large enough to close the previous utterance.

Important limitation: the segment boundary does not establish the exact real speaker-transition time.

### H2 → H1 (~08:57)

The Sprint 2 segment data contains:

- segment: 529.593–547.237 s

The human-confirmed transition at ~537 s falls **inside this single segment**.

Therefore there is no segment gap at the real speaker transition.

Consequence: changing `G` cannot detect this transition, because `G` only operates on gaps between available segments.

### H1 → H3 (~09:11)

The Sprint 2 segment data contains:

- previous segment: 529.593–547.237 s
- next segment: 614.630–627.929 s
- positive gap: 67.393 s

The human-confirmed transition at ~551 s occurs after the previous segment and before the next segment.

Therefore a segment gap exists, and every tested `G` closes the preceding utterance.

However, the segment boundary is approximately 60 seconds away from the human-confirmed transition. The gap therefore provides evidence of a boundary in the input segmentation, but not an accurate estimate of the real speaker-transition time.

## Key finding

The three real speaker transitions do not map one-to-one to segment gaps:

- 1 transition is represented by a positive segment gap;
- 1 transition occurs inside a single input segment and is invisible to `G`;
- 1 transition is followed by a very large segment gap whose boundary is substantially displaced from the real transition.

Therefore Sprint 2 must distinguish two separate properties:

1. **Coverage of real speaker transitions by the input segmentation.**
2. **Grouping behavior of `G` on boundaries that are actually present in the input segmentation.**

A failure of (1) cannot be repaired by tuning `G`.

## Relation to the blind gap sample

The blind sample contained all 18 positive gaps in this session and produced:

- SAME: 18
- TURN_CHANGE: 0
- UNCERTAIN: 0

This result must not be interpreted as evidence that the session contained no speaker changes. The audit above demonstrates that real speaker changes can occur outside the set of usable positive gaps, including one transition occurring inside a single segment.

The blind gap experiment therefore remains valid as a characterization of the sampled **positive segment gaps**, but it is not a complete census of real speaker transitions in the audio.

## Methodological consequence

No `G` value is selected or modified from this audit.

No speaker transition is inserted artificially into the gold gap dataset.

The next evaluation step must keep the two layers separate:

- audio-level speaker-transition coverage;
- segment-gap grouping behavior.

This preserves the validity of the Sprint 2 experiment and avoids attributing upstream segmentation limitations to `G`.
