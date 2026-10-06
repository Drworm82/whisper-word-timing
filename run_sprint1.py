#!/usr/bin/env python3
"""Run Sprint 1 around the existing transcribir.py wrapper.

The existing STT wrapper remains the source of truth for Whisper execution.
This runner creates a reproducible session directory, timestamps completed
stdout blocks, and can optionally perform the latency references and fixed
duration in the same terminal.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import threading
import time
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
    parser.add_argument("--vad", action="store_true", help="Use VAD mode: 30s window, 0.6 threshold, incremental deduplication.")
    parser.add_argument(
        "--latency-markers",
        type=int,
        choices=range(1, 6),
        metavar="N",
        help="Collect N mouth-to-log reference timestamps in this same terminal.",
    )
    parser.add_argument(
        "--duration-minutes",
        type=float,
        help="Automatically stop after this many minutes from session start.",
    )
    return parser


def write_metadata(path: Path, metadata: dict) -> None:
    path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def collect_latency_markers(output: Path, count: int) -> None:
    print()
    print("Sprint 1 — referencias de latencia")
    print("Para cada referencia: ENTER e inmediatamente pronuncia una frase clara.")
    print("Espera a que Whisper procese la frase antes de la siguiente.")
    print()

    with output.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["reference", "timestamp"])
        for index in range(1, count + 1):
            input(f"[{index}/{count}] ENTER justo antes de hablar...")
            timestamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
            writer.writerow([index, timestamp])
            fh.flush()
            print(f"Referencia {index}: {timestamp}")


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
            "mode": "vad" if args.vad else "normal",
            "step_ms": 0 if args.vad else 1000,
            "length_ms": 30000 if args.vad else 8000,
            "keep_ms": 0 if args.vad else 1000,
            "vad_threshold": 0.6 if args.vad else None,
            "no_fallback": True,
        },
    }
    write_metadata(session_dir / "session_meta.json", metadata)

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
    if args.vad:
        cmd.append("--vad")

    print("Sprint 1 session:", session_dir)
    print("Wrapper:", args.wrapper)
    print("Comando:", " ".join(f'"{x}"' if " " in x else x for x in cmd))
    if args.latency_markers:
        print(f"Modo validación: {args.latency_markers} referencias de latencia.")
    if args.duration_minutes:
        print(f"Duración programada: {args.duration_minutes:g} minutos.")
    print("La sesión está iniciando...")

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

    stop_requested = threading.Event()
    reader_done = threading.Event()

    def read_stdout() -> None:
        started = False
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
                    arrival = datetime.now().astimezone().isoformat(timespec="milliseconds")
                    transcript.write(f"[{arrival}] {line}\n")
                    transcript.flush()
        finally:
            reader_done.set()

    stdout_thread = threading.Thread(target=read_stdout, daemon=True)
    stdout_thread.start()

    deadline = (
        time.monotonic() + args.duration_minutes * 60
        if args.duration_minutes is not None
        else None
    )

    try:
        if args.latency_markers:
            collect_latency_markers(
                session_dir / "latency_markers.csv",
                args.latency_markers,
            )
            print()
            print("Referencias completadas. Continúa el audio de prueba.")
            if deadline is not None:
                print(f"El proceso se detendrá automáticamente al cumplir {args.duration_minutes:g} minutos.")

        if deadline is not None:
            while process.poll() is None and time.monotonic() < deadline:
                time.sleep(0.5)
            if process.poll() is None:
                print("\nDuración completada; terminando la sesión...")
                process.terminate()
        else:
            process.wait()

    except KeyboardInterrupt:
        print("\nInterrupción solicitada; terminando la sesión...")
        if process.poll() is None:
            process.terminate()

    try:
        process.wait(timeout=5)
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

    stdout_thread.join(timeout=5)

    stderr = process.stderr.read()
    if stderr.strip():
        print("\n[wrapper stderr]")
        print(stderr.rstrip())

    return_code = process.returncode
    metadata["ended_at"] = datetime.now().astimezone().isoformat(timespec="milliseconds")
    metadata["return_code"] = return_code
    metadata["latency_markers"] = args.latency_markers or 0
    metadata["duration_minutes_requested"] = args.duration_minutes
    write_metadata(session_dir / "session_meta.json", metadata)

    print(f"Proceso terminado con código: {return_code}")
    print(f"Transcript: {transcript_path}")
    print(f"Raw stdout: {session_dir / 'raw_stdout.log'}")
    print(f"Sesión completa: {session_dir}")

    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
