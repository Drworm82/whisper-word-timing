#!/usr/bin/env python3
"""
Near-real-time wrapper for the official whisper-stream executable.

Phase 1:
- low-latency live transcription;
- UTF-8 Spanish output;
- sentence-oriented confirmed text.

Phase 2:
- use the OBS recording with whisper-cli for the final transcription.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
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
    text = clean_ansi(text).replace("\x00", "")
    return " ".join(text.split()).strip()


def is_bad_hallucination(text: str) -> bool:
    low = text.casefold()
    return any(phrase in low for phrase in BAD_PHRASES)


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


def write_confirmed(text: str, transcript_path: Path, last_output: list[str]) -> None:
    for sentence in split_sentences(text):
        if not sentence or is_bad_hallucination(sentence):
            continue

        # Sliding-window whisper-stream can confirm the same final segment
        # more than once. Suppress only immediately repeated identical lines.
        if last_output and last_output[0] == sentence:
            continue

        with transcript_path.open("a", encoding="utf-8", newline="") as out:
            out.write(sentence + "\n")
            out.flush()

        print(sentence, flush=True)
        last_output[:] = [sentence]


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

    # This is the important parser case: whisper-stream redraws hypotheses
    # on one physical line using carriage returns. We must keep only the last
    # visible hypothesis, not concatenate all intermediate hypotheses.
    redraw = "primera hipótesis\rsegunda hipótesis\rhipótesis final"
    assert clean_text(redraw.split("\r")[-1]) == "hipótesis final"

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

    # Start each live run with fresh interpreted output. Raw stdout remains
    # append-only for audit/debugging.
    transcript_path.write_text("", encoding="utf-8")
    debug_path.write_text("", encoding="utf-8")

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

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=0,
    )

    buffer = b""
    started = False
    last_output: list[str] = []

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

                    # Ignore all whisper.cpp startup diagnostics. Transcription
                    # starts only after its explicit prompt.
                    if not started:
                        if PROMPT_RE.match(clean_text(decoded)):
                            started = True
                        continue

                    # whisper-stream redraws the current hypothesis with CR.
                    # The last CR-separated segment is the visible/confirmed
                    # text represented by this output line.
                    visible = decoded.split("\r")[-1]
                    line = clean_text(visible)

                    if not line:
                        continue

                    debug.write(f"CONFIRMED: {line}\n")
                    debug.flush()
                    write_confirmed(line, transcript_path, last_output)

            if buffer and started:
                decoded = clean_ansi(buffer.decode("utf-8", errors="replace"))
                line = clean_text(decoded.split("\r")[-1])
                if line:
                    debug.write(f"FINAL_BUFFER: {line}\n")
                    debug.flush()
                    write_confirmed(line, transcript_path, last_output)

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
