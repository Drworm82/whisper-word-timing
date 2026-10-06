#!/usr/bin/env python3
"""Sample Sprint 1 process-tree and Windows GPU resource counters.

Writes resource_usage.csv beside a Sprint 1 session. CPU and RSS are
aggregated across the runner process tree so the actual whisper-stream child
is included. GPU dedicated usage is a system-level Windows counter, not a
per-process VRAM measurement.
"""

from __future__ import annotations

import argparse
import csv
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path


def process_tree_cpu_and_rss(
    root_pid: int,
    previous: tuple[float, float] | None,
    now: float,
) -> tuple[float | None, float | None, tuple[float, float] | None]:
    if os.name != "nt":
        return None, None, previous

    script = f"""
$root = {root_pid}
$procs = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)
$ids = New-Object System.Collections.Generic.HashSet[int]
[void]$ids.Add($root)
$changed = $true
while ($changed) {{
    $changed = $false
    foreach ($p in $procs) {{
        $pid = [int]$p.ProcessId
        $parent = [int]$p.ParentProcessId
        if ($ids.Contains($parent) -and -not $ids.Contains($pid)) {{
            [void]$ids.Add($pid)
            $changed = $true
        }}
    }}
}}
$cpu = 0.0
$rss = 0.0
$alive = 0
foreach ($id in $ids) {{
    try {{
        $p = Get-Process -Id $id -ErrorAction Stop
        if ($null -ne $p.CPU) {{ $cpu += [double]$p.CPU }}
        $rss += [double]$p.WorkingSet64
        $alive++
    }} catch {{}}
}}
if ($alive -gt 0) {{
    Write-Output ($cpu.ToString([Globalization.CultureInfo]::InvariantCulture))
    Write-Output ($rss.ToString([Globalization.CultureInfo]::InvariantCulture))
    Write-Output $alive
}}
"""
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None, None, previous

    values = result.stdout.strip().splitlines()
    if len(values) < 3:
        return None, None, None

    try:
        cpu_seconds = float(values[0])
        rss_mb = float(values[1]) / (1024 * 1024)
        alive = int(values[2])
    except ValueError:
        return None, None, previous

    if alive <= 0:
        return None, None, None

    cpu_percent = None
    if previous is not None:
        previous_cpu, previous_time = previous
        elapsed = now - previous_time
        if elapsed > 0:
            cpu_percent = max(0.0, (cpu_seconds - previous_cpu) / elapsed * 100.0)

    return cpu_percent, rss_mb, (cpu_seconds, now)


def gpu_dedicated_total_mb() -> float | None:
    if os.name != "nt":
        return None

    script = (
        "$v=Get-Counter '\\GPU Adapter Memory(*)\\Dedicated Usage' "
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
    parser.add_argument("pid", type=int, help="Root wrapper PID; descendants are included.")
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
                    "cpu_percent_process_tree",
                    "rss_mb_process_tree",
                    "gpu_dedicated_total_mb",
                ]
            )
            fh.flush()

        previous = None
        while True:
            now = time.monotonic()
            cpu, rss, previous = process_tree_cpu_and_rss(args.pid, previous, now)
            gpu = gpu_dedicated_total_mb()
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
