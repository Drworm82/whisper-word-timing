#!/usr/bin/env python3
"""
Wrapper for the official whisper-stream executable.

The wrapper does not modify whisper.cpp. It:
- launches whisper-stream in VAD mode with timestamps;
- preserves raw stdout;
- parses transcription blocks and segments;
- records relative and absolute segment times;
- filters only runs of >=3 identical segments for the clean view;
- confirms text conservatively across successive hypotheses and window expiry.

Expected repository layout:
  whisper-word-timing/
    transcribir.py

The whisper.cpp checkout is configured by the command line arguments.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional


START_RE = re.compile(
    r"^### Transcription (\d+) START \| t0 = (\d+) ms \| t1 = (\d+) ms\s*$"
)
END_RE = re.compile(r"^### Transcription (\d+) END\s*$")
SEG_RE = re.compile(
    r"^\s*\[([^\]]+) --> ([^\]]+)\]\s*(.*?)\s*$"
)


def normalize_word(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[¿¡]", "", s)
    s = re.sub(r"[^\wáéíóúüñ'-]+", "", s, flags=re.UNICODE)
    return s


def parse_time(text: str) -> float:
    text = text.strip()
    parts = text.split(":")
    if len(parts) == 2:
        mm, ss = parts
        return int(mm) * 60 + float(ss)
    if len(parts) == 3:
        hh, mm, ss = parts
        return int(hh) * 3600 + int(mm) * 60 + float(ss)
    return float(text)


def fmt_ms(ms: int) -> str:
    ms = max(0, int(ms))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


@dataclass
class Token:
    text: str
    norm: str
    start_ms: int
    end_ms: int


@dataclass
class Segment:
    start_ms: int
    end_ms: int
    text: str

    def tokens(self, abs_t0_ms: int) -> list[Token]:
        words = re.findall(r"\S+", self.text)
        if not words:
            return []

        total_chars = sum(len(w) for w in words)
        if total_chars <= 0:
            return []

        out: list[Token] = []
        duration = max(1, self.end_ms - self.start_ms)
        cursor = self.start_ms

        for i, word in enumerate(words):
            if i == len(words) - 1:
                nxt = self.end_ms
            else:
                nxt = self.start_ms + round(
                    duration
                    * (sum(len(w) for w in words[: i + 1]) / total_chars)
                )

            out.append(
                Token(
                    text=word,
                    norm=normalize_word(word),
                    start_ms=abs_t0_ms + cursor,
                    end_ms=abs_t0_ms + max(cursor + 1, nxt),
                )
            )
            cursor = nxt

        return out


@dataclass
class Block:
    number: int
    t0_ms: int
    t1_ms: int
    segments: list[Segment] = field(default_factory=list)

    def clean_segments(self) -> list[Segment]:
        if not self.segments:
            return []

        result: list[Segment] = []
        i = 0
        while i < len(self.segments):
            j = i + 1
            key = normalize_word(self.segments[i].text)
            while (
                j < len(self.segments)
                and normalize_word(self.segments[j].text) == key
            ):
                j += 1

            run_len = j - i
            if run_len < 3 or not key:
                result.extend(self.segments[i:j])

            i = j

        return result

    def tokens(self) -> list[Token]:
        out: list[Token] = []
        for seg in self.clean_segments():
            out.extend(seg.tokens(self.t0_ms))
        return [t for t in out if t.norm]


class StreamParser:
    def __init__(self, raw_path: Path, jsonl_path: Path):
        self.raw_path = raw_path
        self.jsonl_path = jsonl_path
        self.block: Optional[Block] = None
        self.blocks: list[Block] = []
        self.raw = raw_path.open("ab", buffering=0)
        self.jsonl = jsonl_path.open("a", encoding="utf-8", buffering=1)

    def close(self) -> None:
        self.raw.close()
        self.jsonl.close()

    def feed_line(self, line: str) -> Optional[Block]:
        self.raw.write((line + "\n").encode("utf-8", errors="replace"))

        m = START_RE.match(line)
        if m:
            if self.block is not None:
                self._finish_block(self.block)
            self.block = Block(
                number=int(m.group(1)),
                t0_ms=int(m.group(2)),
                t1_ms=int(m.group(3)),
            )
            return None

        m = END_RE.match(line)
        if m and self.block is not None:
            finished = self.block
            self._finish_block(finished)
            self.block = None
            self.blocks.append(finished)
            return finished

        m = SEG_RE.match(line)
        if m and self.block is not None:
            start = int(round(parse_time(m.group(1)) * 1000))
            end = int(round(parse_time(m.group(2)) * 1000))
            text = m.group(3).strip()
            if text:
                self.block.segments.append(Segment(start, end, text))

        return None

    def _finish_block(self, block: Block) -> None:
        clean = block.clean_segments()
        payload = {
            "block": block.number,
            "t0_ms": block.t0_ms,
            "t1_ms": block.t1_ms,
            "segments": [
                {
                    "start_ms": s.start_ms,
                    "end_ms": s.end_ms,
                    "abs_start_ms": block.t0_ms + s.start_ms,
                    "abs_end_ms": block.t0_ms + s.end_ms,
                    "text": s.text,
                }
                for s in clean
            ],
        }
        self.jsonl.write(json.dumps(payload, ensure_ascii=False) + "\n")


class OutputWriter:
    def __init__(self, transcript_path: Path, debug_path: Path):
        self.transcript = transcript_path.open("a", encoding="utf-8")
        self.debug = debug_path.open("a", encoding="utf-8")

    def close(self) -> None:
        self.transcript.close()
        self.debug.close()

    def debug_line(self, text: str) -> None:
        self.debug.write(text + "\n")
        self.debug.flush()

    def write_tokens(self, tokens: list[Token], reason: str) -> None:
        if not tokens:
            return

        text = " ".join(t.text for t in tokens).strip()
        if not text:
            return

        start = tokens[0].start_ms
        end = tokens[-1].end_ms
        line = f"[{fmt_ms(start)} --> {fmt_ms(end)}] {text}"
        self.transcript.write(line + "\n")
        self.transcript.flush()
        print(f">> {line}", flush=True)
        self.debug_line(f"CONFIRMED {reason}: {line}")


class MergeEngine:
    """
    Conservative block merge.

    In VAD mode the same audio is retranscribed repeatedly. When the window
    slides, the old hypothesis contains a prefix that disappears from the new
    window. That prefix is confirmed by expiry. The remaining overlap is
    compared exactly by normalized words.

    No fuzzy matching is used.
    """

    def __init__(self, writer: OutputWriter, min_agreement_words: int = 4):
        self.writer = writer
        self.min_agreement_words = min_agreement_words
        self.previous: Optional[Block] = None
        self.confirmed_until_ms = 0

    @staticmethod
    def common_prefix(a: list[Token], b: list[Token]) -> int:
        n = min(len(a), len(b))
        i = 0
        while i < n and a[i].norm == b[i].norm:
            i += 1
        return i

    @staticmethod
    def overlap_suffix_prefix(
        old: list[Token], new: list[Token], min_words: int
    ) -> tuple[list[Token], list[Token]]:
        if not old or not new:
            return [], []

        max_k = min(len(old), len(new))
        for k in range(max_k, min_words - 1, -1):
            if [t.norm for t in old[-k:]] == [t.norm for t in new[:k]]:
                return old[-k:], new[:k]

        return [], []

    def process(self, block: Block) -> None:
        current = block.tokens()

        if self.previous is None:
            self.previous = block
            self.writer.debug_line(
                f"BLOCK {block.number}: initial hypothesis "
                f"t0={block.t0_ms} t1={block.t1_ms} words={len(current)}"
            )
            return

        old = self.previous.tokens()

        # 1. Anything in the previous hypothesis that has fallen completely
        #    before the new window start can no longer be revised.
        expired = [
            t for t in old
            if t.end_ms <= block.t0_ms and t.end_ms > self.confirmed_until_ms
        ]
        if expired:
            self.writer.write_tokens(expired, "window-expiry")
            self.confirmed_until_ms = max(
                self.confirmed_until_ms, expired[-1].end_ms
            )

        # 2. Compare the still-overlapping hypotheses.
        old_overlap = [
            t for t in old
            if t.end_ms > block.t0_ms and t.end_ms > self.confirmed_until_ms
        ]
        new_overlap = [
            t for t in current
            if t.end_ms > block.t0_ms and t.end_ms > self.confirmed_until_ms
        ]

        cp = self.common_prefix(old_overlap, new_overlap)

        # If the overlap has a substantial common prefix, confirm it.
        if cp >= self.min_agreement_words:
            stable = [
                t for t in new_overlap[:cp]
                if t.start_ms >= self.confirmed_until_ms
            ]
            if stable:
                self.writer.write_tokens(stable, "two-block-agreement")
                self.confirmed_until_ms = max(
                    self.confirmed_until_ms, stable[-1].end_ms
                )
        else:
            # Handle a shifted window where the same exact sequence appears
            # at a slightly different segment boundary.
            old_tail, new_head = self.overlap_suffix_prefix(
                old_overlap, new_overlap, self.min_agreement_words
            )
            if new_head:
                stable = [
                    t for t in new_head
                    if t.start_ms >= self.confirmed_until_ms
                ]
                if stable:
                    self.writer.write_tokens(stable, "overlap-agreement")
                    self.confirmed_until_ms = max(
                        self.confirmed_until_ms, stable[-1].end_ms
                    )

        self.writer.debug_line(
            f"BLOCK {block.number}: t0={block.t0_ms} t1={block.t1_ms} "
            f"old_words={len(old)} new_words={len(current)} "
            f"expired={len(expired)} common_prefix={cp} "
            f"confirmed_until={self.confirmed_until_ms}"
        )

        self.previous = block

    def flush(self) -> None:
        if self.previous is None:
            return

        final_tokens = [
            t for t in self.previous.tokens()
            if t.end_ms > self.confirmed_until_ms
        ]
        if final_tokens:
            self.writer.write_tokens(final_tokens, "final-flush")
            self.confirmed_until_ms = final_tokens[-1].end_ms


def run_stream(
    exe: Path,
    model: Path,
    capture_device: int,
    output_dir: Path,
) -> int:
    output_dir.mkdir(parents=True, exist_ok=True)

    raw_path = output_dir / "raw_stdout.log"
    jsonl_path = output_dir / "segmentos.jsonl"
    transcript_path = output_dir / "transcript_final.txt"
    debug_path = output_dir / "merge_debug.log"

    cmd = [
        str(exe),
        "-m", str(model),
        "-l", "es",
        "-c", str(capture_device),
        "--step", "0",
        "--length", "30000",
        "-vth", "0.8",
        "-nf",
    ]

    print("Comando:", " ".join(cmd), flush=True)

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=0,
    )

    parser = StreamParser(raw_path, jsonl_path)
    writer = OutputWriter(transcript_path, debug_path)
    merge = MergeEngine(writer)

    buffer = b""

    try:
        assert proc.stdout is not None

        while True:
            chunk = proc.stdout.read(4096)
            if not chunk:
                break

            buffer += chunk

            while b"\n" in buffer:
                raw_line, buffer = buffer.split(b"\n", 1)
                line = raw_line.decode("utf-8", errors="replace").rstrip("\r")
                block = parser.feed_line(line)
                if block is not None:
                    merge.process(block)

        if buffer:
            line = buffer.decode("utf-8", errors="replace").rstrip("\r")
            block = parser.feed_line(line)
            if block is not None:
                merge.process(block)

    except KeyboardInterrupt:
        print("\nInterrumpido.", flush=True)
    finally:
        merge.flush()
        parser.close()
        writer.close()

        if proc.poll() is None:
            proc.terminate()

    return proc.returncode or 0


def selftest() -> None:
    def make_block(n: int, t0: int, texts: list[str]) -> Block:
        segs = []
        cursor = 0
        for text in texts:
            duration = 1000
            segs.append(Segment(cursor, cursor + duration, text))
            cursor += duration
        return Block(n, t0, t0 + cursor, segs)

    class MemoryWriter:
        def __init__(self):
            self.items = []
        def write_tokens(self, tokens, reason):
            self.items.append((reason, " ".join(t.text for t in tokens)))
        def debug_line(self, text):
            pass

    w = MemoryWriter()
    e = MergeEngine(w, min_agreement_words=4)

    e.process(make_block(0, 0, ["uno dos tres cuatro cinco seis"]))
    e.process(make_block(1, 0, ["uno dos tres cuatro siete ocho"]))
    assert w.items == [("two-block-agreement", "uno dos tres cuatro")], w.items

    e.process(make_block(2, 5000, ["cuatro siete ocho nueve diez once"]))
    assert any("cinco seis" in x[1] for x in w.items) is False

    # Expiry test with tokenized segments.
    w2 = MemoryWriter()
    e2 = MergeEngine(w2, min_agreement_words=4)
    e2.process(make_block(0, 0, ["uno dos tres cuatro cinco seis"]))
    e2.process(make_block(1, 5000, ["seis siete ocho nueve diez once"]))
    assert any(reason == "window-expiry" for reason, _ in w2.items), w2.items

    # Repetition filter: 3 identical segments disappear, 2 remain.
    b = Block(
        0, 0, 3000,
        [
            Segment(0, 1000, "Gracias."),
            Segment(1000, 2000, "Gracias."),
            Segment(2000, 3000, "Gracias."),
            Segment(3000, 4000, "Hola."),
            Segment(4000, 5000, "Hola."),
        ],
    )
    clean = b.clean_segments()
    assert [s.text for s in clean] == ["Hola.", "Hola."], [s.text for s in clean]

    print("SELFTEST OK")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--whisper-stream", type=Path)
    ap.add_argument("--model", type=Path)
    ap.add_argument("--capture-device", type=int, default=2)
    ap.add_argument(
        "--output-dir",
        type=Path,
        default=Path("salida"),
    )
    args = ap.parse_args()

    if args.selftest:
        selftest()
        return 0

    if not args.whisper_stream or not args.model:
        ap.error(
            "indica --whisper-stream y --model, o usa --selftest"
        )

    if not args.whisper_stream.exists():
        raise SystemExit(f"No existe whisper-stream: {args.whisper_stream}")
    if not args.model.exists():
        raise SystemExit(f"No existe el modelo: {args.model}")

    return run_stream(
        args.whisper_stream,
        args.model,
        args.capture_device,
        args.output_dir,
    )


if __name__ == "__main__":
    raise SystemExit(main())
