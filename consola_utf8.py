#!/usr/bin/env python3
"""UTF-8 console launcher for the official whisper-stream executable.

This file does not alter Whisper's transcription parameters. It only reads the
native process output as UTF-8 bytes and writes Unicode text to the console.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


EXE = Path(r"C:\Users\Enrique\Desktop\whisper.cpp\whisper.cpp\build\bin\Release\whisper-stream.exe")
MODEL = Path(r"C:\Users\Enrique\Desktop\whisper.cpp\whisper.cpp\ggml-large-v3-turbo.bin")

# Keep this command exactly aligned with the direct test that was already working.
CMD = [
    str(EXE),
    "-m", str(MODEL),
    "-l", "es",
    "-c", "2",
    "-t", "4",
    "--step", "1000",
    "--length", "10000",
    "--keep", "500",
    "-nf",
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    if not EXE.exists():
        raise SystemExit(f"No existe whisper-stream: {EXE}")
    if not MODEL.exists():
        raise SystemExit(f"No existe el modelo: {MODEL}")

    print("Salida UTF-8. Parámetros de Whisper sin cambios.", flush=True)

    proc = subprocess.Popen(
        CMD,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=0,
    )

    assert proc.stdout is not None
    decoder = __import__("codecs").getincrementaldecoder("utf-8")(errors="replace")

    try:
        while True:
            chunk = proc.stdout.read(4096)
            if not chunk:
                break
            text = decoder.decode(chunk, final=False)
            if text:
                sys.stdout.write(text)
                sys.stdout.flush()

        tail = decoder.decode(b"", final=True)
        if tail:
            sys.stdout.write(tail)
            sys.stdout.flush()

    except KeyboardInterrupt:
        print("\nInterrumpido.", flush=True)
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()

    return proc.returncode or 0


if __name__ == "__main__":
    raise SystemExit(main())
