#!/usr/bin/env python3
"""Sample Sprint 1 process and Windows GPU resource counters.

Writes resource_usage.csv beside a Sprint 1 session. This is intentionally
best-effort: if a Windows GPU counter is unavailable, GPU usage is left empty.
"""

from __future__ import annotations

import argparse
import csv
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path


def process_cpu_and_rss(pid: int) -> tuple[float | None, float | None]:
    try:
        import psutil  # type: ignore
    except ImportError:
        return None, None

    try:
        proc = psutil.Process(pid)
        cpu = proc.cpu_percent(interval=None)
        rss_mb = proc.memory_info().rss / (1024 * 1024)
        return cpu, rss_mb
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return None, None


def gpu_dedicated_mb() -> float | None:
    if os.name != "nt":
        return None

    script = (
        "$v=Get-Counter '\GPU Adapter Memory(*)\Dedicated Usage' "
        "-ErrorAction SilentlyContinue; "
        "if ($v) { ($v.CounterSamples | Measure-Object -Property CookedValue -Sum).Sum }"
    )
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=3,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None

    if result.returncode != 0:
        return None

    value = result.stdout.strip().splitlines()
    if not value:
        return None

    try:
        return float(value[-1]) / (1024 * 1024)
    except ValueError:
        return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("pid", type=int)
    parser.add_argument("output", type=Path)
    parser.add_argument("--interval", type=float, default=1.0)
    args = parser.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    new_file = not args.output.exists()

    with args.output.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if new_file:
            writer.writerow(
                [
                    "timestamp",
                    "pid",
                    "cpu_percent",
                    "rss_mb",
                    "gpu_dedicated_mb",
                ]
            )
            fh.flush()

        while True:
            cpu, rss = process_cpu_and_rss(args.pid)
            gpu = gpu_dedicated_mb()
            writer.writerow(
                [
                    datetime.now().astimezone().isoformat(timespec="milliseconds"),
                    args.pid,
                    "" if cpu is None else f"{cpu:.2f}",
                    "" if rss is None else f"{rss:.2f}",
                    "" if gpu is None else f"{gpu:.2f}",
                ]
            )
            fh.flush()

            if cpu is None and rss is None:
                return 0

            time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
