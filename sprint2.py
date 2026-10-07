"""Offline utterance grouping and heuristic question detection for Sprint 2.

This module deliberately has no live/audio/Gemini/RAG dependencies.
It operates on already timestamped, committed transcript segments.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata
from typing import Iterable, Sequence


GAP_CANDIDATES_S = (0.8, 1.0, 1.5, 2.0, 3.0)

# Deliberately exclude unaccented "que" from R2 because it is highly ambiguous.
_INTERROGATIVE_PREFIXES = (
    "qué", "quien", "quién", "quienes", "quiénes",
    "cual", "cuál", "cuales", "cuáles",
    "cuando", "cuándo", "donde", "dónde",
    "como", "cómo",
    "cuanto", "cuánto", "cuanta", "cuánta",
    "cuantos", "cuántos", "cuantas", "cuántas",
)
_MULTIWORD_INTERROGATIVES = ("por qué", "por que", "para qué", "para que")


@dataclass(frozen=True)
class TranscriptSegment:
    session_id: str
    t0_ms: float
    t1_ms: float
    text: str


@dataclass(frozen=True)
class Utterance:
    session_id: str
    index: int
    t0_ms: float
    t1_ms: float
    trigger_ms: float
    segments: tuple[TranscriptSegment, ...]
    text: str


@dataclass(frozen=True)
class QuestionDetection:
    r1: bool
    r2: bool
    is_question: bool


@dataclass(frozen=True)
class QuestionExample:
    session_id: str
    utterance_id: str
    text: str
    expected_question: bool


@dataclass(frozen=True)
class QuestionMetrics:
    total: int
    true_positive: int
    true_negative: int
    false_positive: int
    false_negative: int
    precision: float
    recall: float
    f1: float


@dataclass(frozen=True)
class GoldUtterance:
    session_id: str
    utterance_id: str
    t0_ms: float
    t1_ms: float


@dataclass(frozen=True)
class UtteranceMetrics:
    gold_count: int
    predicted_count: int
    correctly_delimited: int
    premature_cuts: int
    incorrect_merges: int
    duplicates: int
    boundary_errors_ms: tuple[float, ...]


def _clean(text: str) -> str:
    return " ".join(text.strip().split())


def _normalize(text: str) -> str:
    text = _clean(text).casefold()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return " ".join(text.split())


def _starts_with_interrogative(text: str) -> bool:
    """Conservative lexical R2 heuristic.

    Unaccented leading "que" is excluded because it is also an extremely
    common relative/conjunctive word. Explicit punctuation remains R1.
    """
    normalized = _clean(text).casefold()
    normalized = re.sub(r"[^\w\sáéíóúüñ]", " ", normalized, flags=re.UNICODE)
    normalized = " ".join(normalized.split())
    if not normalized:
        return False
    for phrase in _MULTIWORD_INTERROGATIVES:
        if normalized == phrase or normalized.startswith(phrase + " "):
            return True
    first = normalized.split(" ", 1)[0]
    return first in _INTERROGATIVE_PREFIXES


def detect_question(text: str) -> QuestionDetection:
    cleaned = _clean(text)
    r1 = "¿" in cleaned or "?" in cleaned
    r2 = _starts_with_interrogative(cleaned)
    return QuestionDetection(r1=r1, r2=r2, is_question=r1 or r2)

@dataclass(frozen=True)
class QuestionCandidate:
    session_id: str
    utterance_index: int
    t0_ms: float
    t1_ms: float
    text: str
    detection_rule: str


def _char_span_to_time(
    utterance: Utterance,
    start: int,
    end: int,
) -> tuple[float, float]:
    """Map an utterance text span back to its source segment envelope."""
    offset = 0
    first_t0 = utterance.t0_ms
    last_t1 = utterance.t1_ms
    found_start = False
    mapped_t0 = first_t0
    mapped_t1 = last_t1

    for segment in utterance.segments:
        segment_start = offset
        segment_end = offset + len(segment.text)
        if not found_start and start < segment_end:
            mapped_t0 = segment.t0_ms
            found_start = True
        if found_start and end <= segment_end:
            mapped_t1 = segment.t1_ms
            return mapped_t0, mapped_t1
        offset = segment_end + 1

    return mapped_t0, mapped_t1


def extract_question_candidates(utterance: Utterance) -> list[QuestionCandidate]:
    """Locate explicit interrogative spans inside an utterance.

    R1 is preferred when punctuation gives an explicit question span.
    R2 can supply a conservative leading interrogative span when R1 is absent.
    """
    text = utterance.text
    candidates: list[QuestionCandidate] = []

    explicit = list(re.finditer(r"¿[^?\n]{1,300}\?", text, flags=re.UNICODE))
    if explicit:
        for match in explicit:
            question_text = _clean(match.group(0))
            t0_ms, t1_ms = _char_span_to_time(
                utterance, match.start(), match.end()
            )
            candidates.append(
                QuestionCandidate(
                    session_id=utterance.session_id,
                    utterance_index=utterance.index,
                    t0_ms=t0_ms,
                    t1_ms=t1_ms,
                    text=question_text,
                    detection_rule="R1",
                )
            )
        return candidates

    # A bare question mark is weaker than ¿...? but still belongs to R1.
    bare = list(re.finditer(r"[^.!?\n]{2,300}\?", text, flags=re.UNICODE))
    for match in bare:
        question_text = _clean(match.group(0))
        if not _starts_with_interrogative(question_text):
            continue
        t0_ms, t1_ms = _char_span_to_time(
            utterance, match.start(), match.end()
        )
        candidates.append(
            QuestionCandidate(
                session_id=utterance.session_id,
                utterance_index=utterance.index,
                t0_ms=t0_ms,
                t1_ms=t1_ms,
                text=question_text,
                detection_rule="R1+R2",
            )
        )
    if candidates:
        return candidates

    if _starts_with_interrogative(text):
        match = re.match(r"(.+?)(?:[.!?]+|$)", text, flags=re.UNICODE)
        if match:
            question_text = _clean(match.group(1))
            if question_text:
                t0_ms, t1_ms = _char_span_to_time(
                    utterance, match.start(1), match.end(1)
                )
                candidates.append(
                    QuestionCandidate(
                        session_id=utterance.session_id,
                        utterance_index=utterance.index,
                        t0_ms=t0_ms,
                        t1_ms=t1_ms,
                        text=question_text,
                        detection_rule="R2",
                    )
                )

    return candidates


def group_utterances(
    segments: Iterable[TranscriptSegment],
    gap_s: float,
) -> list[Utterance]:
    """Group committed segments when each consecutive gap is strictly < G.

    A gap >= G closes the preceding utterance.
    Trigger = end_of_last_segment + G.
    """

    if gap_s < 0:
        raise ValueError("gap_s must be non-negative")

    ordered = sorted(
        (segment for segment in segments if _clean(segment.text)),
        key=lambda item: (item.session_id, item.t0_ms, item.t1_ms),
    )
    if not ordered:
        return []

    utterances: list[Utterance] = []
    current: list[TranscriptSegment] = []

    def flush() -> None:
        if not current:
            return
        first = current[0]
        last = current[-1]
        utterances.append(
            Utterance(
                session_id=first.session_id,
                index=len(utterances),
                t0_ms=first.t0_ms,
                t1_ms=last.t1_ms,
                trigger_ms=last.t1_ms + gap_s * 1000.0,
                segments=tuple(current),
                text=_clean(" ".join(segment.text for segment in current)),
            )
        )

    previous: TranscriptSegment | None = None
    for segment in ordered:
        if previous is None:
            current.append(segment)
        elif segment.session_id != previous.session_id:
            flush()
            current.clear()
            current.append(segment)
        else:
            gap_ms = segment.t0_ms - previous.t1_ms
            if gap_ms >= gap_s * 1000.0:
                flush()
                current.clear()
            current.append(segment)
        previous = segment

    flush()
    return utterances


def evaluate_question_detector(
    examples: Sequence[QuestionExample],
    rule: str = "or",
) -> QuestionMetrics:
    if rule not in {"r1", "r2", "or"}:
        raise ValueError("rule must be one of: r1, r2, or")

    tp = tn = fp = fn = 0
    for example in examples:
        result = detect_question(example.text)
        predicted = {
            "r1": result.r1,
            "r2": result.r2,
            "or": result.is_question,
        }[rule]
        if predicted and example.expected_question:
            tp += 1
        elif predicted and not example.expected_question:
            fp += 1
        elif not predicted and example.expected_question:
            fn += 1
        else:
            tn += 1

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (
        2.0 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )
    return QuestionMetrics(
        total=len(examples),
        true_positive=tp,
        true_negative=tn,
        false_positive=fp,
        false_negative=fn,
        precision=precision,
        recall=recall,
        f1=f1,
    )


def _overlap_ms(left_t0: float, left_t1: float, right_t0: float, right_t1: float) -> float:
    return max(0.0, min(left_t1, right_t1) - max(left_t0, right_t0))


def evaluate_utterance_boundaries(
    predicted: Sequence[Utterance],
    gold: Sequence[GoldUtterance],
    *,
    boundary_tolerance_ms: float,
) -> UtteranceMetrics:
    """Compare predicted and manually labelled utterance intervals.

    Matching is temporal. The caller must choose and document the boundary
    tolerance; this function does not invent one.
    """

    if boundary_tolerance_ms < 0:
        raise ValueError("boundary_tolerance_ms must be non-negative")

    predicted = list(predicted)
    gold = list(gold)
    assigned: dict[int, list[int]] = {}

    for pi, pred in enumerate(predicted):
        overlaps = [
            (gi, _overlap_ms(pred.t0_ms, pred.t1_ms, g.t0_ms, g.t1_ms))
            for gi, g in enumerate(gold)
            if g.session_id == pred.session_id
        ]
        overlaps = [(gi, amount) for gi, amount in overlaps if amount > 0]
        if overlaps:
            best = max(overlaps, key=lambda item: (item[1], -item[0]))[0]
            assigned.setdefault(best, []).append(pi)

    correctly_delimited = 0
    premature_cuts = 0
    incorrect_merges = 0
    boundary_errors: list[float] = []

    for gi, pred_indices in assigned.items():
        g = gold[gi]
        if len(pred_indices) > 1:
            premature_cuts += len(pred_indices) - 1
        if len(pred_indices) == 1:
            p = predicted[pred_indices[0]]
            start_error = abs(p.t0_ms - g.t0_ms)
            end_error = abs(p.t1_ms - g.t1_ms)
            boundary_errors.extend((start_error, end_error))
            if start_error <= boundary_tolerance_ms and end_error <= boundary_tolerance_ms:
                correctly_delimited += 1

    for p in predicted:
        overlapping_gold = {
            gi for gi, g in enumerate(gold)
            if g.session_id == p.session_id
            and _overlap_ms(p.t0_ms, p.t1_ms, g.t0_ms, g.t1_ms) > 0
        }
        if len(overlapping_gold) > 1:
            incorrect_merges += 1

    seen: set[tuple[str, float, float]] = set()
    duplicates = 0
    for p in predicted:
        key = (p.session_id, p.t0_ms, p.t1_ms)
        if key in seen:
            duplicates += 1
        else:
            seen.add(key)

    return UtteranceMetrics(
        gold_count=len(gold),
        predicted_count=len(predicted),
        correctly_delimited=correctly_delimited,
        premature_cuts=premature_cuts,
        incorrect_merges=incorrect_merges,
        duplicates=duplicates,
        boundary_errors_ms=tuple(boundary_errors),
    )


def trigger_latency_ms(
    utterances: Sequence[Utterance],
    reference_question_end_ms: dict[str, float],
) -> list[float]:
    """Return trigger_time - reference_question_end for matched utterances."""

    values: list[float] = []
    for utterance in utterances:
        reference = reference_question_end_ms.get(
            f"{utterance.session_id}:{utterance.index}"
        )
        if reference is not None:
            values.append(utterance.trigger_ms - reference)
    return values
