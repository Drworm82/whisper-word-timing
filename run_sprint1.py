#!/usr/bin/env python3
"""Run Sprint 1 around the existing transcribir.py wrapper.

The existing STT wrapper remains the source of truth for Whisper execution.
This runner only creates a reproducible session directory and timestamps
completed stdout blocks when they arrive at this process.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def session_name() -> str:
    return datetime.now().astimezone().strftime("%Y%m%d_%H%M%S")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Sprint 1 live transcript session runner."
    )
    parser.add_argument("--whisper-stream", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--capture-device", type=int, default=2)
    parser.add_argument("--output-root", type=Path, default=Path("sessions"))
    parser.add_argument("--wrapper", type=Path, default=Path("transcribir.py"))
    parser.add_argument("--resource-monitor", type=Path, default=Path("monitor_s1_resources.py"))
    return parser


def main() -> int:
    args = build_parser().parse_args()

    if not args.whisper_stream.is_file():
        raise SystemExit(f"No existe whisper-stream: {args.whisper_stream}")
    if not args.model.is_file():
        raise SystemExit(f"No existe el modelo: {args.model}")
    if not args.wrapper.is_file():
        raise SystemExit(f"No existe el wrapper: {args.wrapper}")
    if not args.resource_monitor.is_file():
        raise SystemExit(f"No existe el monitor de recursos: {args.resource_monitor}")

    session_dir = args.output_root / session_name()
    session_dir.mkdir(parents=True, exist_ok=False)
    transcript_path = session_dir / "transcript_live.txt"
    metadata = {
        "session_dir": str(session_dir),
        "capture_device": args.capture_device,
        "whisper_stream": str(args.whisper_stream),
        "model": str(args.model),
        "wrapper": str(args.wrapper),
        "started_at": datetime.now().astimezone().isoformat(timespec="milliseconds"),
        "parameters": {
            "language": "es",
            "threads": 4,
            "step_ms": 1000,
            "length_ms": 8000,
            "keep_ms": 1000,
            "no_fallback": True,
        },
    }
    (session_dir / "session_meta.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    cmd = [
        sys.executable,
        str(args.wrapper),
        "--whisper-stream",
        str(args.whisper_stream),
        "--model",
        str(args.model),
        "--capture-device",
        str(args.capture_device),
        "--output-dir",
        str(session_dir),
        "--no-transcript",
    ]

    print("Sprint 1 session:", session_dir)
    print("Wrapper:", args.wrapper)
    print("Comando:", " ".join(f'"{x}"' if " " in x else x for x in cmd))
    print("La sesión continúa hasta Ctrl+C.")

    started = False
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    resource_path = session_dir / "resource_usage.csv"
    resource_monitor = subprocess.Popen(
        [
            sys.executable,
            str(args.resource_monitor),
            str(process.pid),
            str(resource_path),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    assert process.stdout is not None
    assert process.stderr is not None

    try:
        with transcript_path.open("w", encoding="utf-8", newline="") as transcript:
            for raw_line in process.stdout:
                line = raw_line.replace("\x00", "").strip()
                if not line:
                    continue

                if line.startswith("Comando:"):
                    started = True
                    continue

                if not started or line == "Interrumpido.":
                    continue

                arrival = datetime.now().astimezone().isoformat(
                    timespec="milliseconds"
                )
                # run_sprint1 is the sole owner of transcript_live.txt; the child
                # wrapper is explicitly prevented from writing this file.
                transcript.write(f"[{arrival}] {line}\n")
                transcript.flush()
    except KeyboardInterrupt:
        print("\nInterrupción solicitada; terminando la sesión...")
        if process.poll() is None:
            process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    if resource_monitor.poll() is None:
        resource_monitor.terminate()
        try:
            resource_monitor.wait(timeout=3)
        except subprocess.TimeoutExpired:
            resource_monitor.kill()
            resource_monitor.wait()

    stderr = process.stderr.read()
    if stderr.strip():
        print("\n[wrapper stderr]")
        print(stderr.rstrip())

    return_code = process.wait()
    metadata["ended_at"] = datetime.now().astimezone().isoformat(timespec="milliseconds")
    metadata["return_code"] = return_code
    (session_dir / "session_meta.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Proceso terminado con código: {return_code}")
    print(f"Transcript: {transcript_path}")
    print(f"Raw stdout: {session_dir / 'raw_stdout.log'}")

    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
