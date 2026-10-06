#!/usr/bin/env python3
"""Record five independent reference timestamps for Sprint 1 latency tests."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
import argparse


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("latency_markers.csv"))
    args = parser.parse_args()
    output = args.output
    print("Sprint 1 — referencias de latencia")
    print("Para cada referencia: presiona ENTER e inmediatamente pronuncia la frase.")
    print("Espera a que Whisper procese la frase antes de la siguiente.")
    print()

    rows = []
    for index in range(1, 6):
        input(f"[{index}/5] ENTER justo antes de hablar...")
        timestamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
        print(f"Referencia {index}: {timestamp}")
        rows.append((index, timestamp))

    with output.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["reference", "t_reference"])
        writer.writerows(rows)

    print(f"Guardado: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
