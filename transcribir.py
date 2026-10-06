#!/usr/bin/env python3
"""Near-real-time wrapper for official whisper-stream with boundary reconciliation."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
PROMPT_RE = re.compile(r"^\s*\[Start speaking\]\s*$", re.I)
SENTENCE_RE = re.compile(r"""(.+?[.!?]+(?:[»”"']+)?)(?=\s+|$)""", re.UNICODE)

BAD_PHRASES = (
    "subtítulos por la comunidad de amara.org",
    "gracias por ver",
    "suscríbete",
)


def configure_utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def clean_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def clean_text(text: str) -> str:
    return " ".join(clean_ansi(text).replace("\x00", "").split()).strip()


def is_bad_hallucination(text: str) -> bool:
    low = text.casefold()
    if any(phrase in low for phrase in BAD_PHRASES):
        return True

    ws = words(text)
    if len(ws) >= 6:
        norm = [norm_word(w) for w in ws]
        counts = {}
        for w in norm:
            counts[w] = counts.get(w, 0) + 1
        most_common = max(counts.values())
        # Reject pathological single-word loops such as "Gracias." repeated
        # many times, while preserving ordinary repeated words in speech.
        if most_common >= 6 and most_common / len(norm) >= 0.6:
            return True

    # Reject repeated multi-word loops such as:
    # "de la doctora de la doctora de la doctora".
    # Requiring three repetitions keeps ordinary phrases from being discarded.
    if len(ws) >= 9:
        norm = [norm_word(w) for w in ws]
        for n in (2, 3):
            if len(norm) >= n * 3:
                for i in range(0, len(norm) - n * 3 + 1):
                    phrase = norm[i:i + n]
                    if (
                        phrase
                        and norm[i + n:i + 2 * n] == phrase
                        and norm[i + 2 * n:i + 3 * n] == phrase
                    ):
                        return True

    return False


def split_sentences(text: str) -> list[str]:
    text = clean_text(text)
    if not text:
        return []
    out: list[str] = []
    pos = 0
    for match in SENTENCE_RE.finditer(text):
        sentence = match.group(1).strip()
        if sentence:
            out.append(sentence)
        pos = match.end()
    tail = text[pos:].strip()
    if tail:
        out.append(tail)
    return out


def words(text: str) -> list[str]:
    return re.findall(r"[\wÁÉÍÓÚÜÑáéíóúüñ]+", clean_text(text), re.UNICODE)


def norm_word(word: str) -> str:
    return re.sub(r"[^\wáéíóúüñ]", "", word.casefold(), flags=re.UNICODE)


def reconcile_boundary(previous: str, current: str) -> tuple[str, str]:
    """Reconcile only the boundary between two closed hypotheses.

    The interior of both hypotheses is left untouched. Returns the previous
    block and the cleaned current block.
    """
    prev_words = words(previous)
    curr_words = words(current)
    if not prev_words or not curr_words:
        return previous, current

    prev_norm = [norm_word(w) for w in prev_words]
    curr_norm = [norm_word(w) for w in curr_words]

    # Rule 1: strict prefix fragment at the end of the previous block:
    # "quinta generación se" -> next block starts "sean".
    if prev_words:
        tail = prev_norm[-1]
        first = curr_norm[0]
        if (
            len(tail) >= 2
            and len(first) > len(tail)
            and first.startswith(tail)
        ):
            previous = re.sub(
                rf"\s+{re.escape(prev_words[-1])}(?=[.!?,;:]?\s*$)",
                "",
                previous,
            ).rstrip()
            prev_words = words(previous)
            prev_norm = [norm_word(w) for w in prev_words]

    # Rule 2: exact overlap of 1-3 words at the boundary. We require at
    # least two words unless the first current word is itself a strict prefix
    # case handled above.
    max_overlap = min(3, len(prev_norm), len(curr_norm))
    overlap = 0
    for n in range(max_overlap, 0, -1):
        if prev_norm[-n:] == curr_norm[:n]:
            if n == 1 and len(curr_norm[0]) < 5:
                continue
            overlap = n
            break
    if overlap:
        curr_words = curr_words[overlap:]
        current = " ".join(curr_words).strip()
        curr_norm = [norm_word(w) for w in curr_words]

    # Rule 3: if the previous block ends with a word that reappears very
    # early in the next block, remove the repeated prefix from the current
    # block. This handles the common sliding-window pattern:
    # "México" -> "de México a través...".
    if prev_norm:
        tail = prev_norm[-1]
        search_limit = min(3, len(curr_norm))
        repeated_at = next(
            (i for i in range(search_limit) if curr_norm[i] == tail),
            None,
        )
        if repeated_at is not None and repeated_at > 0:
            current = " ".join(curr_words[repeated_at + 1:]).strip()
            curr_words = words(current)
            curr_norm = [norm_word(w) for w in curr_words]

    # Rule 4: if the next block begins with a phrase that appears inside
    # the previous block's final ~6 words, the previous tail is unstable.
    # Cut the previous block at that repeated phrase and remove that repeated
    # phrase from the current block. This keeps the interior of both blocks
    # intact and lets the next block contribute only the new continuation.
    curr_words = words(current)
    if len(curr_words) >= 2:
        curr_norm = [norm_word(w) for w in curr_words]
        prefix_len = min(3, len(curr_norm))
        search_start = max(0, len(prev_norm) - 6)
        found = False

        for n in range(prefix_len, 1, -1):
            target = curr_norm[:n]

            # If the next block repeats the beginning of the previous block,
            # keep the previous block intact and remove only the repeated
            # prefix from the current block.
            if prev_norm[:n] == target and len(prev_norm) > n:
                current = " ".join(curr_words[n:]).strip()
                found = True
                break

            for i in range(search_start, len(prev_norm) - n + 1):
                if i > 0 and prev_norm[i:i + n] == target and i + n < len(prev_norm):
                    previous = " ".join(prev_words[:i]).strip()
                    current = " ".join(curr_words[n:]).strip()
                    found = True
                    break
            if found:
                break

    return previous, current



VAD_SEGMENT_RE = re.compile(r"^\s*\[(\d{2}):(\d{2}):(\d{2})\.(\d{3})\s+-->\s+(\d{2}):(\d{2}):(\d{2})\.(\d{3})\]\s*(.*)$")
VAD_START_RE = re.compile(r"^\s*###\s+Transcription\s+(\d+)\s+START\s*\|\s*t0\s*=\s*([0-9.]+)\s*ms\s*\|\s*t1\s*=\s*([0-9.]+)\s*ms\s*$", re.I)
VAD_END_RE = re.compile(r"^\s*###\s+Transcription\s+\d+\s+END\b", re.I)


@dataclass(frozen=True)
class VadSegment:
    relative_t0_ms: float
    relative_t1_ms: float
    absolute_t0_ms: float
    absolute_t1_ms: float
    text: str


def _clock_to_ms(hours: str, minutes: str, seconds: str, millis: str) -> float:
    return (((int(hours) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(millis))


def parse_vad_segment(line: str, transcription_t0_ms: float) -> VadSegment | None:
    """Parse whisper's segment timestamps and convert them to process time."""
    match = VAD_SEGMENT_RE.match(line)
    if not match:
        return None
    relative_t0_ms = _clock_to_ms(*match.group(1, 2, 3, 4))
    relative_t1_ms = _clock_to_ms(*match.group(5, 6, 7, 8))
    return VadSegment(
        relative_t0_ms=relative_t0_ms,
        relative_t1_ms=relative_t1_ms,
        absolute_t0_ms=transcription_t0_ms + relative_t0_ms,
        absolute_t1_ms=transcription_t0_ms + relative_t1_ms,
        text=clean_text(match.group(9)),
    )


def normalized_words(text: str) -> list[str]:
    return [norm_word(word) for word in words(text)]


def drop_leading_words(text: str, count: int) -> str:
    """Remove a word prefix while preserving punctuation in the remainder."""
    if count <= 0:
        return text.strip()

    word_pattern = re.compile(r"\b[\wÁÉÍÓÚÜÑáéíóúüñ]+\b", re.UNICODE)
    matches = list(word_pattern.finditer(text))
    if count >= len(matches):
        return ""

    remainder = text[matches[count - 1].end():]
    # Boundary punctuation belongs to the repeated hypothesis; discard it.
    return re.sub(r"^[\\s,;:]+", "", remainder).strip()


def longest_prefix_overlap(previous: str, current: str, minimum_words: int = 3) -> int:
    """Return the largest current-prefix that matches the end of the previous window."""
    prev = normalized_words(previous)
    curr = normalized_words(current)
    if len(curr) < minimum_words or len(prev) < minimum_words:
        return 0

    max_n = min(len(curr), len(prev))
    for n in range(max_n, minimum_words - 1, -1):
        if prev[-n:] == curr[:n]:
            return n
    return 0


@dataclass(frozen=True)
class CommittedSegment:
    """A segment that has been accepted into the stable transcript."""

    t0_ms: float
    t1_ms: float
    text: str


class VadDeduplicator:
    """Legacy text reconciler kept for unit coverage and fine boundary cleanup."""

    def __init__(self, history_words: int = 180) -> None:
        self.committed_words: list[str] = []
        self.committed_text: list[str] = []
        self.history_words = history_words

    @staticmethod
    def _is_pathological_repetition(text: str) -> bool:
        normalized = normalized_words(text)
        return len(normalized) >= 4 and len(set(normalized)) == 1

    def emit_new(self, current_window: str) -> str:
        current_window = clean_text(current_window)
        if not current_window or self._is_pathological_repetition(current_window):
            return ""

        current_words = normalized_words(current_window)
        if not current_words:
            return ""

        previous = self.committed_words[-self.history_words:]
        overlap = 0
        max_n = min(len(previous), len(current_words))
        for n in range(max_n, 7, -1):
            target = current_words[:n]
            if any(
                previous[index:index + n] == target
                for index in range(len(previous) - n + 1)
            ):
                overlap = n
                break

        new_text = drop_leading_words(current_window, overlap) if overlap else current_window
        new_text = clean_text(new_text)
        if new_text:
            self.committed_words.extend(normalized_words(new_text))
            self.committed_text.append(new_text)
            if len(self.committed_words) > self.history_words * 2:
                self.committed_words = self.committed_words[-self.history_words * 2:]
        return new_text


class VadTemporalReconciler:
    """Commit VAD segments by audio time; keep the newest edge provisional.

    A segment is eligible for commitment when it ends before the current
    window's end minus a safety margin. The reconciler uses absolute audio
    timestamps, so repeated independent Whisper windows do not need to be
    consecutive.
    """

    def __init__(self, edge_margin_ms: float = 1500.0) -> None:
        self.edge_margin_ms = edge_margin_ms
        self.committed: list[CommittedSegment] = []
        # Pending is a provisional timeline that survives across windows.
        # A new Whisper window may revise/resegment this tail, but it must not
        # erase audio that the newer window does not cover.
        self.pending: list[VadSegment] = []
        self.partial: list[VadSegment] = []
        self.committed_horizon_ms = -1.0

    @property
    def committed_text(self) -> str:
        return " ".join(segment.text for segment in self.committed).strip()

    def _already_committed(self, segment: VadSegment) -> bool:
        return segment.absolute_t1_ms <= self.committed_horizon_ms

    @staticmethod
    def _overlaps(left: VadSegment, right: VadSegment) -> bool:
        return (
            left.absolute_t0_ms < right.absolute_t1_ms
            and right.absolute_t0_ms < left.absolute_t1_ms
        )

    @staticmethod
    def _new_hypothesis_covers_pending(
        new: VadSegment,
        old: VadSegment,
    ) -> bool:
        # Replace only when the new hypothesis fully covers the old
        # provisional interval. A hypothesis that starts earlier but ends in
        # the middle would still leave an uncovered suffix, so replacing it
        # would lose audio just as surely as replacing from a later start.
        return (
            new.absolute_t0_ms <= old.absolute_t0_ms
            and new.absolute_t1_ms >= old.absolute_t1_ms
        )

    def _merge_pending(
        self,
        new_segments: list[VadSegment],
    ) -> set[int]:
        # Start from the previous provisional timeline. New windows revise
        # only the audio they actually cover; uncovered provisional prefixes
        # remain pending instead of disappearing.
        kept = list(self.pending)
        protected: set[int] = set()

        for new in new_segments:
            if self._already_committed(new):
                continue

            overlaps = [
                old for old in kept
                if self._overlaps(old, new)
            ]
            replaceable = [
                old for old in overlaps
                if self._new_hypothesis_covers_pending(new, old)
            ]

            if replaceable:
                replaced = {id(old) for old in replaceable}
                kept = [
                    old for old in kept
                    if id(old) not in replaced
                ]

            if overlaps and not replaceable:
                # The new window starts inside an existing provisional
                # segment. Keep the older segment intact so its uncovered
                # prefix cannot disappear, and protect it from commitment
                # during this window because the overlap is still unstable.
                protected.update(id(old) for old in overlaps)
                continue

            if not overlaps or replaceable:
                kept.append(new)

        self.pending = sorted(
            kept,
            key=lambda item: (item.absolute_t0_ms, item.absolute_t1_ms),
        )
        return protected

    def _commit_crossing_segment(
        self,
        segment: VadSegment,
    ) -> CommittedSegment | None:
        """Commit the new portion of a segment that crosses the stable horizon.

        Segment timestamps are not word timestamps, so the only safe way to
        split a segment at the committed horizon is to require a strong text
        overlap with the already committed suffix. The overlap identifies the
        repeated prefix; the remaining text is the new material.
        """
        if segment.absolute_t0_ms >= self.committed_horizon_ms:
            return None
        if segment.absolute_t1_ms <= self.committed_horizon_ms:
            return None

        overlap_words = longest_prefix_overlap(
            self.committed_text,
            segment.text,
            minimum_words=3,
        )
        if overlap_words <= 0:
            return None

        new_text = drop_leading_words(segment.text, overlap_words)
        if not new_text:
            return None

        return CommittedSegment(
            t0_ms=self.committed_horizon_ms,
            t1_ms=segment.absolute_t1_ms,
            text=new_text,
        )

    def process_window(
        self,
        segments: list[VadSegment],
        window_t1_ms: float,
    ) -> tuple[list[CommittedSegment], list[VadSegment]]:
        if not segments:
            return [], self.partial

        ordered = sorted(
            segments,
            key=lambda item: (item.absolute_t0_ms, item.absolute_t1_ms),
        )
        cutoff_ms = window_t1_ms - self.edge_margin_ms

        protected = self._merge_pending(ordered)

        newly_committed: list[CommittedSegment] = []
        remaining: list[VadSegment] = []

        for segment in self.pending:
            if id(segment) in protected:
                # A tail-overlap normally protects the old provisional segment.
                # If that old segment crosses the stable horizon, its repeated
                # prefix can be reconciled safely against committed text and
                # the newly uncovered suffix can be committed once it is
                # outside the edge margin.
                if segment.absolute_t0_ms < self.committed_horizon_ms:
                    crossing = self._commit_crossing_segment(segment)
                    if crossing is not None and segment.absolute_t1_ms <= cutoff_ms:
                        self.committed.append(crossing)
                        newly_committed.append(crossing)
                        self.committed_horizon_ms = max(
                            self.committed_horizon_ms, crossing.t1_ms
                        )
                        continue
                remaining.append(segment)
                continue

            if segment.absolute_t1_ms <= self.committed_horizon_ms:
                continue

            # A segment may straddle the committed horizon. It can be
            # emitted only when text alignment identifies the already
            # committed prefix; otherwise keep it provisional.
            if segment.absolute_t0_ms < self.committed_horizon_ms:
                crossing = self._commit_crossing_segment(segment)
                if crossing is not None and segment.absolute_t1_ms <= cutoff_ms:
                    self.committed.append(crossing)
                    newly_committed.append(crossing)
                    self.committed_horizon_ms = max(
                        self.committed_horizon_ms, crossing.t1_ms
                    )
                    continue
                remaining.append(segment)
                continue

            if segment.absolute_t1_ms <= cutoff_ms:
                committed = CommittedSegment(
                    t0_ms=segment.absolute_t0_ms,
                    t1_ms=segment.absolute_t1_ms,
                    text=segment.text,
                )
                self.committed.append(committed)
                newly_committed.append(committed)
                self.committed_horizon_ms = max(
                    self.committed_horizon_ms, committed.t1_ms
                )
            else:
                remaining.append(segment)

        self.pending = remaining
        self.partial = list(remaining)

        if newly_committed:
            self.committed.sort(key=lambda item: (item.t0_ms, item.t1_ms))
            self.committed_horizon_ms = max(
                self.committed_horizon_ms,
                max(segment.t1_ms for segment in self.committed),
            )

        return newly_committed, self.partial

def run_vad_stream(
    exe: Path,
    model: Path,
    capture_device: int,
    output_dir: Path,
    write_transcript: bool = True,
) -> int:
    """Run official whisper-stream VAD mode and emit incremental text."""
    output_dir.mkdir(parents=True, exist_ok=True)
    configure_utf8_stdout()

    raw_path = output_dir / "raw_stdout.log"
    transcript_path = output_dir / "transcript_live.txt"
    debug_path = output_dir / "live_debug.log"

    if write_transcript:
        transcript_path.write_text("", encoding="utf-8")
    debug_path.write_text("", encoding="utf-8")

    cmd = [
        str(exe), "-m", str(model), "-l", "es", "-c", str(capture_device),
        "-t", "4", "--step", "0", "--length", "30000",
        "--vad-thold", "0.6",
    ]
    print("Comando:", " ".join(cmd), flush=True)

    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0
    )

    reconciler = VadTemporalReconciler(edge_margin_ms=1500.0)
    in_transcription = False
    transcription_number = 0
    transcription_lines: list[str] = []
    transcription_segments: list[VadSegment] = []
    transcription_t0_ms: float | None = None
    transcription_t1_ms: float | None = None

    try:
        assert proc.stdout is not None
        with (
            raw_path.open("ab", buffering=0) as raw,
            debug_path.open("a", encoding="utf-8", buffering=1) as debug,
        ):
            for raw_line in iter(proc.stdout.readline, b""):
                raw.write(raw_line)
                decoded = clean_ansi(raw_line.decode("utf-8", errors="replace")).rstrip("\r\n")
                cleaned = clean_text(decoded)

                start_match = VAD_START_RE.match(cleaned)
                if start_match:
                    in_transcription = True
                    transcription_lines = []
                    transcription_segments = []
                    transcription_number = int(start_match.group(1))
                    transcription_t0_ms = float(start_match.group(2))
                    transcription_t1_ms = float(start_match.group(3))
                    continue

                if in_transcription and VAD_END_RE.match(cleaned):
                    in_transcription = False
                    window = clean_text(" ".join(transcription_lines))
                    newly_committed, partial = reconciler.process_window(
                        transcription_segments,
                        transcription_t1_ms or 0.0,
                    )
                    new_text = " ".join(segment.text for segment in newly_committed).strip()
                    debug.write(
                        f"VAD_TRANSCRIPTION {transcription_number}: "
                        f"t0_ms={transcription_t0_ms} t1_ms={transcription_t1_ms} "
                        f"window_chars={len(window)} committed_chars={len(new_text)} "
                        f"partial_segments={len(partial)} "
                        f"committed_horizon_ms={reconciler.committed_horizon_ms}: {new_text}\n"
                    )
                    for segment_index, segment in enumerate(transcription_segments):
                        debug.write(
                            f"VAD_SEGMENT {transcription_number}.{segment_index}: "
                            f"rel_t0_ms={segment.relative_t0_ms:.1f} "
                            f"rel_t1_ms={segment.relative_t1_ms:.1f} "
                            f"abs_t0_ms={segment.absolute_t0_ms:.1f} "
                            f"abs_t1_ms={segment.absolute_t1_ms:.1f}: {segment.text}\n"
                        )
                    for segment_index, segment in enumerate(partial):
                        debug.write(
                            f"VAD_PARTIAL {transcription_number}.{segment_index}: "
                            f"abs_t0_ms={segment.absolute_t0_ms:.1f} "
                            f"abs_t1_ms={segment.absolute_t1_ms:.1f}: {segment.text}\n"
                        )
                    debug.flush()
                    if new_text:
                        write_block(
                            new_text,
                            transcript_path if write_transcript else None,
                        )
                    continue

                if in_transcription and transcription_t0_ms is not None:
                    segment = parse_vad_segment(decoded, transcription_t0_ms)
                    if segment is not None and segment.text:
                        transcription_segments.append(segment)
                        transcription_lines.append(segment.text)

    except KeyboardInterrupt:
        print("\nInterrumpido.", flush=True)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()

    return proc.returncode or 0

def write_block(text: str, transcript_path: Path | None) -> None:
    text = clean_text(text)
    if not text or is_bad_hallucination(text):
        return
    if transcript_path is not None:
        with transcript_path.open("a", encoding="utf-8", newline="") as out:
            out.write(text + "\n")
    print(text, flush=True)


def selftest() -> None:
    configure_utf8_stdout()

    p, c = reconcile_boundary(
        "quinta generación se",
        "sean todas y todos ustedes bienvenidos",
    )
    assert p == "quinta generación"
    assert c == "sean todas y todos ustedes bienvenidos"

    p, c = reconcile_boundary(
        "del programa del programa",
        "del programa universitario de gobierno",
    )
    assert p == "del programa del programa"
    assert c == "universitario de gobierno"

    p, c = reconcile_boundary(
        "Nos honra contar con la presencia",
        "presencia de personalidades destacadas",
    )
    assert p == "Nos honra contar con la presencia"
    assert c == "de personalidades destacadas"

    p, c = reconcile_boundary(
        "módulos del diplomado",
        "diplomado. Damos inicio a este acto",
    )
    assert p == "módulos del diplomado"
    assert c == "Damos inicio a este acto"

    assert is_bad_hallucination(
        "Gracias. Gracias. Gracias. Gracias. Gracias. Gracias. Gracias. Gracias."
    )
    assert is_bad_hallucination(
        "honor a la doctora de la doctora de la doctora de la doctora de la doctora"
    )
    assert not is_bad_hallucination(
        "Gracias, gracias por acompañarnos y gracias por estar aquí."
    )

    p, c = reconcile_boundary(
        "México",
        "de México a través del programa universitario",
    )
    assert p == "México"
    assert c == "a través del programa universitario"

    p, c = reconcile_boundary(
        "Presiden este acto",
        "Presiden este acto la maestra Lorena Rodríguez León",
    )
    assert p == "Presiden este acto"
    assert c == "la maestra Lorena Rodríguez León"

    p, c = reconcile_boundary(
        "la presencia de la Universidad de México",
        "la presencia de personalidades destacadas",
    )
    assert p == "la presencia de la Universidad de México"
    assert c == "personalidades destacadas"

    p, c = reconcile_boundary(
        "la maestra Lina",
        "la maestra Nora del Consuelo Goris Mayans",
    )
    assert p == "la maestra Lina"
    assert c == "Nora del Consuelo Goris Mayans"

    print("SELFTEST OK")


def run_stream(exe: Path, model: Path, capture_device: int, output_dir: Path, write_transcript: bool = True) -> int:
    output_dir.mkdir(parents=True, exist_ok=True)
    configure_utf8_stdout()

    raw_path = output_dir / "raw_stdout.log"
    transcript_path = output_dir / "transcript_live.txt"
    debug_path = output_dir / "live_debug.log"
    transcript_path.write_text("", encoding="utf-8")
    debug_path.write_text("", encoding="utf-8")

    cmd = [
        str(exe), "-m", str(model), "-l", "es", "-c", str(capture_device),
        "-t", "4", "--step", "1000", "--length", "8000", "--keep", "1000",
        "-nf",
    ]
    print("Comando:", " ".join(cmd), flush=True)

    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0
    )
    buffer = b""
    started = False
    previous_block = ""
    previous_hypothesis_time = None
    hypothesis_number = 0

    try:
        assert proc.stdout is not None
        with (
            raw_path.open("ab", buffering=0) as raw,
            debug_path.open("a", encoding="utf-8", buffering=1) as debug,
        ):
            while True:
                chunk = proc.stdout.read(4096)
                if not chunk:
                    break
                raw.write(chunk)
                buffer += chunk

                while b"\n" in buffer:
                    raw_line, buffer = buffer.split(b"\n", 1)
                    decoded = raw_line.decode("utf-8", errors="replace")
                    decoded = clean_ansi(decoded).rstrip("\r")

                    if not started:
                        if PROMPT_RE.match(clean_text(decoded)):
                            started = True
                        continue

                    hypothesis = clean_text(decoded.split("\r")[-1])
                    if not hypothesis:
                        continue

                    now_mono = time.monotonic()
                    hypothesis_number += 1
                    if previous_hypothesis_time is None:
                        interval_ms = None
                    else:
                        interval_ms = (now_mono - previous_hypothesis_time) * 1000.0
                    previous_hypothesis_time = now_mono
                    if interval_ms is None:
                        debug.write(f"HYPOTHESIS {hypothesis_number}: interval_ms=NA: {hypothesis}\n")
                    else:
                        debug.write(f"HYPOTHESIS {hypothesis_number}: interval_ms={interval_ms:.1f}: {hypothesis}\n")
                    debug.flush()

                    # Each newline from whisper-stream closes a block.
                    # Reconcile only with the immediately preceding block.
                    if previous_block:
                        previous_block, hypothesis = reconcile_boundary(
                            previous_block, hypothesis
                        )
                        # If the previous block changed, rewrite the last line
                        # rather than emitting a second conflicting line.
                        lines = transcript_path.read_text(
                            encoding="utf-8"
                        ).splitlines()
                        if lines:
                            lines[-1] = previous_block
                            transcript_path.write_text(
                                "\n".join(lines) + "\n", encoding="utf-8"
                            )

                    if hypothesis:
                        write_block(hypothesis, transcript_path if write_transcript else None)
                        previous_block = hypothesis

            if buffer and started:
                decoded = clean_ansi(buffer.decode("utf-8", errors="replace"))
                hypothesis = clean_text(decoded.split("\r")[-1])
                if hypothesis:
                    debug.write(f"PROVISIONAL: {hypothesis}\n")
                    print(hypothesis, flush=True)

    except KeyboardInterrupt:
        print("\nInterrumpido.", flush=True)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()

    return proc.returncode or 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Near-real-time Spanish transcription wrapper with boundary reconciliation."
    )
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--whisper-stream", type=Path)
    ap.add_argument("--model", type=Path)
    ap.add_argument("--capture-device", type=int, default=2)
    ap.add_argument("--output-dir", type=Path, default=Path("salida"))
    ap.add_argument("--no-transcript", action="store_true", help="Do not write transcript_live.txt; keep transcript ownership with the caller.")
    ap.add_argument("--vad", action="store_true", help="Use VAD sliding-window mode.")
    args = ap.parse_args()

    if args.selftest:
        selftest()
        return 0
    if not args.whisper_stream or not args.model:
        ap.error("indica --whisper-stream y --model, o usa --selftest")
    if not args.whisper_stream.exists():
        raise SystemExit(f"No existe whisper-stream: {args.whisper_stream}")
    if not args.model.exists():
        raise SystemExit(f"No existe el modelo: {args.model}")

    if args.vad:
        return run_vad_stream(args.whisper_stream, args.model, args.capture_device, args.output_dir, write_transcript=not args.no_transcript)
    return run_stream(args.whisper_stream, args.model, args.capture_device, args.output_dir, write_transcript=not args.no_transcript)


if __name__ == "__main__":
    raise SystemExit(main())
