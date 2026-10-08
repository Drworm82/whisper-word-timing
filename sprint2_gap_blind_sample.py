"""Create a reproducible blind sample of positive gaps for human audio labeling.

This tool deliberately does not expose detector outcomes, utterance grouping,
or previous human labels in its printed sample. It only selects gap locations.
"""
from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

from sprint2_gap_census import BIN_LABELS

DEFAULT_SEED = 42

# Previously reviewed manually in session 20261007_123139.
# These are excluded from the new blind sample to avoid contamination.
DEFAULT_EXCLUDED_GAP_INDEXES = (2, 6, 7, 8, 9, 10)


def load_positive_gaps(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [row for row in rows if row["kind"] == "POSITIVE_GAP"]


def sample_by_bin(
    rows: list[dict],
    *,
    seed: int,
    per_bin: int,
    excluded_gap_indexes: set[int],
) -> list[dict]:
    eligible = [
        row for row in rows
        if int(row["gap_index"]) not in excluded_gap_indexes
    ]
    rng = random.Random(seed)
    selected: list[dict] = []

    for bin_label in BIN_LABELS:
        candidates = [row for row in eligible if row["bin"] == bin_label]
        rng.shuffle(candidates)
        selected.extend(candidates if per_bin <= 0 else candidates[:per_bin])

    selected.sort(key=lambda row: (BIN_LABELS.index(row["bin"]), int(row["gap_index"])))
    return selected


def write_blind_sample(path: Path, rows: list[dict], seed: int) -> None:
    fields = [
        "blind_id",
        "session_id",
        "gap_index",
        "gap_s",
        "bin",
        "prev_t1_ms",
        "next_t0_ms",
        "audio_center_ms",
        "label",
        "timing_status",
        "notes",
    ]
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for index, row in enumerate(rows, start=1):
            midpoint = (
                float(row["prev_t1_ms"]) + float(row["next_t0_ms"])
            ) / 2.0
            writer.writerow({
                "blind_id": f"B{index:03d}",
                "session_id": row["session_id"],
                "gap_index": row["gap_index"],
                "gap_s": row["gap_s"],
                "bin": row["bin"],
                "prev_t1_ms": row["prev_t1_ms"],
                "next_t0_ms": row["next_t0_ms"],
                "audio_center_ms": f"{midpoint:.1f}",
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
        "--per-bin",
        type=int,
        default=0,
        help="0 selects every eligible gap; otherwise select up to N per bin.",
    )
    parser.add_argument(
        "--exclude-gap-index",
        type=int,
        action="append",
        default=list(DEFAULT_EXCLUDED_GAP_INDEXES),
    )
    args = parser.parse_args()

    rows = load_positive_gaps(args.census)
    excluded = set(args.exclude_gap_index)
    selected = sample_by_bin(
        rows,
        seed=args.seed,
        per_bin=args.per_bin,
        excluded_gap_indexes=excluded,
    )

    output = args.output or Path("sprint2_gap_blind_sample.csv")
    output.parent.mkdir(parents=True, exist_ok=True)
    write_blind_sample(output, selected, args.seed)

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
