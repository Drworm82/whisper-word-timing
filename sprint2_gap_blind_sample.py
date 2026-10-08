"""Create a reproducible blind sample of positive gaps for human audio labeling.

The sample intentionally hides gap duration/bin and detector outcomes. It
outputs only fixed audio windows around selected gap locations plus blank
human-label fields.
"""
from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

from sprint2_gap_census import BIN_LABELS

DEFAULT_SEED = 42


def load_positive_gaps(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [row for row in rows if row["kind"] == "POSITIVE_GAP"]


def sample_by_bin(rows: list[dict], *, seed: int, per_bin: int,
                  excluded_gap_indexes: set[int]) -> list[dict]:
    eligible = [r for r in rows if int(r["gap_index"]) not in excluded_gap_indexes]
    rng = random.Random(seed)
    selected: list[dict] = []
    for bin_label in BIN_LABELS:
        candidates = [r for r in eligible if r["bin"] == bin_label]
        rng.shuffle(candidates)
        selected.extend(candidates if per_bin <= 0 else candidates[:per_bin])
    return selected


def write_blind_sample(path: Path, rows: list[dict]) -> None:
    fields = [
        "blind_id", "session_id", "gap_index",
        "window_start_ms", "window_end_ms",
        "label", "timing_status", "notes",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for index, row in enumerate(rows, start=1):
            center = (
                float(row["prev_t1_ms"]) + float(row["next_t0_ms"])
            ) / 2.0
            writer.writerow({
                "blind_id": f"B{index:03d}",
                "session_id": row["session_id"],
                "gap_index": row["gap_index"],
                "window_start_ms": max(0, int(center - 3000)),
                "window_end_ms": int(center + 3000),
                "label": "",
                "timing_status": "",
                "notes": "",
            })


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create a reproducible blind sample of positive gaps."
    )
    parser.add_argument("--census", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--per-bin", type=int, default=0,
        help="0 selects every eligible gap; otherwise select up to N per bin.",
    )
    parser.add_argument(
        "--exclude-gap-index", type=int, action="append", default=[],
        help="Previously reviewed census gap index; repeat for multiple indexes.",
    )
    args = parser.parse_args()

    rows = load_positive_gaps(args.census)
    excluded = set(args.exclude_gap_index)
    selected = sample_by_bin(
        rows, seed=args.seed, per_bin=args.per_bin,
        excluded_gap_indexes=excluded,
    )

    output = args.output or Path("sprint2_gap_blind_sample.csv")
    write_blind_sample(output, selected)

    print(f"seed: {args.seed}")
    print(f"positive_gaps_in_census: {len(rows)}")
    print(f"excluded_gap_indexes: {sorted(excluded)}")
    print(f"blind_sample_size: {len(selected)}")
    print(f"output: {output}")
    print("selected_counts_by_bin:")
    for label in BIN_LABELS:
        count = sum(row["bin"] == label for row in selected)
        if count:
            print(f"  {label}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
