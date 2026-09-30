#!/usr/bin/env python3
"""
Live wrapper for the official whisper-stream executable.

Phase 1 goal:
- near-real-time transcription during a class;
- low latency is more important than perfect offline transcription;
- UTF-8 output for Spanish accents;
- confirmed text is split into readable sentences when possible.

The official whisper.cpp executable is not modified.

Recommended live configuration:
  --step 1000 --length 8000 --keep 200 -mt 0 -nf

Phase 2 (after class) should use the recorded OBS audio with whisper-cli
for the final high-quality transcription and timestamps.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path


ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
PROMPT_RE = re.compile(r"^\s*\[Start speaking\]\s*$", re.I)

# Sentence-ending punctuation. We intentionally do not split on commas or
# semicolons because Whisper may use them inside a grammatical sentence.
SENTENCE_RE = re.compile(r"(.+?[.!?]+(?:[»”"']+)?)(?=\s+|$)", re.UNICODE)

# Common silence/video hallucinations. This is deliberately conservative.
BAD_PHRASES = (
    "subtítulos por la comunidad de amara.org",
    "gracias por ver",
    "suscríbete",
)


def configure_utf8_stdout() -> None:
    """Make Python's console output UTF-8 on Windows when possible."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def clean_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def clean_text(text: str) -> str:
    text = clean_ansi(text)
    text = text.replace("\x00", "")
    return " ".join(text.split()).strip()


def is_bad_hallucination(text: str) -> bool:
    low = text.casefold()
    return any(phrase in low for phrase in BAD_PHRASES)


def split_sentences(text: str) -> list[str]:
    """
    Split only when Whisper has supplied sentence-ending punctuation.

    If Whisper gives a line without terminal punctuation, keep it as one unit
    rather than inventing a boundary.
    """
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


def write_confirmed(
    text: str,
    transcript_path: Path,
    show_prefix: str = "",
) -> None:
    """
    Write confirmed text as UTF-8, preferably one sentence per line.

    The live stream may confirm a chunk containing several sentences. We split
    only at punctuation already present in Whisper's output, so formatting
    cannot change the recognized words.
    """
    for sentence in split_sentences(text):
        if not sentence or is_bad_hallucination(sentence):
            continue

        with transcript_path.open("a", encoding="utf-8", newline="") as out:
            out.write(sentence + "\n")
            out.flush()

        print(f"{show_prefix}{sentence}", flush=True)


def selftest() -> None:
    configure_utf8_stdout()

    sample = (
        "El doctor Eduardo Robledo Rincón, coordinador del programa universitario "
        "de gobierno de la UNAM. El doctor Armando Tomé González, director de la "
        "Facultad de Contaduría y Administración."
    )
    sentences = split_sentences(sample)
    assert sentences == [
        "El doctor Eduardo Robledo Rincón, coordinador del programa universitario de gobierno de la UNAM.",
        "El doctor Armando Tomé González, director de la Facultad de Contaduría y Administración.",
    ], sentences

    assert "Rincón" in sentences[0]
    assert "Tomé" in sentences[1]
    assert "González" in sentences[1]
    assert "Contaduría" in sentences[1]

    assert is_bad_hallucination("Gracias por ver el video.")
    assert not is_bad_hallucination("Muchas gracias por su presencia.")

    print("SELFTEST OK")


def run_stream(
    exe: Path,
    model: Path,
    capture_device: int,
    output_dir: Path,
) -> int:
    output_dir.mkdir(parents=True, exist_ok=True)
    configure_utf8_stdout()

    raw_path = output_dir / "raw_stdout.log"
    transcript_path = output_dir / "transcript_live.txt"
    debug_path = output_dir / "live_debug.log"

    cmd = [
        str(exe),
        "-m", str(model),
        "-l", "es",
        "-c", str(capture_device),
        "-t", "4",
        "--step", "1000",
        "--length", "8000",
        "--keep", "200",
        "-mt", "0",
        "-nf",
    ]

    print("Comando:", " ".join(cmd), flush=True)

    # We read bytes ourselves so UTF-8 decoding is explicit and independent
    # of the Windows console code page.
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=0,
    )

    buffer = b""
    last_partial = ""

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

                # whisper-stream uses CR to redraw the current hypothesis and
                # LF when it confirms a line. We keep only the confirmed line
                # for the transcript file.
                while b"\n" in buffer:
                    raw_line, buffer = buffer.split(b"\n", 1)
                    line = raw_line.decode("utf-8", errors="replace")
                    line = clean_ansi(line).rstrip("\r")
                    line = clean_text(line)

                    if not line or PROMPT_RE.match(line):
                        continue

                    debug.write(f"CONFIRMED: {line}\n")
                    debug.flush()

                    # Some terminals/streams may leave a CR-delimited partial
                    # hypothesis before the newline. Use the final visible
                    # portion as the confirmed text.
                    if "\r" in line:
                        line = line.split("\r")[-1].strip()

                    if line:
                        write_confirmed(line, transcript_path)

                # Keep the incomplete UTF-8-safe bytes for the next read.
                # We do not attempt to display partial hypotheses here; the
                # official whisper-stream already handles its live redraw.

            if buffer:
                line = clean_text(buffer.decode("utf-8", errors="replace"))
                if line and not PROMPT_RE.match(line):
                    debug.write(f"FINAL_BUFFER: {line}\n")
                    debug.flush()
                    write_confirmed(line, transcript_path)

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
        description="Near-real-time Spanish transcription wrapper for official whisper-stream."
    )
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--whisper-stream", type=Path)
    ap.add_argument("--model", type=Path)
    ap.add_argument("--capture-device", type=int, default=2)
    ap.add_argument("--output-dir", type=Path, default=Path("salida"))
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

    return run_stream(
        args.whisper_stream,
        args.model,
        args.capture_device,
        args.output_dir,
    )


if __name__ == "__main__":
    raise SystemExit(main())
