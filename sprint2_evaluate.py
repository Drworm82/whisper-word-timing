"""Evaluate Sprint 2 question detection against a manually reviewed provisional gold set.

The gold file is deliberately limited to question classification. Its utterance
times are PROXY because the session has no audio/video reference. Boundary
metrics are therefore not inferred from this file.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from sprint2 import QuestionExample, evaluate_question_detector


VALID_LABELS = {"Q_INFO", "Q_CHECK", "Q_RHET", "NO_QUESTION", "AMBIGUOUS"}


def load_gold(path: Path, gap_s: float) -> dict[str, dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    selected = {}
    for row in rows:
        if float(row["gap_s"]) != gap_s:
            continue
        label = row["question_label"].strip()
        if label not in VALID_LABELS:
            raise ValueError(f"Invalid gold label: {label!r}")
        selected[row["utterance_id"]] = row

    return selected


def load_candidates(path: Path, gap_s: float) -> dict[str, dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    return {
        row["utterance_id"]: row
        for row in rows
        if float(row["gap_s"]) == gap_s
    }


def evaluate(candidate_path: Path, gold_path: Path, gap_s: float) -> dict:
    gold = load_gold(gold_path, gap_s)
    candidates = load_candidates(candidate_path, gap_s)

    missing = sorted(set(gold) - set(candidates))
    extra = sorted(set(candidates) - set(gold))
    if missing or extra:
        raise ValueError(
            f"Gold/candidate mismatch: missing={missing}, extra={extra}"
        )

    examples: list[QuestionExample] = []
    ambiguous = 0
    for utterance_id, gold_row in gold.items():
        label = gold_row["question_label"]
        if label == "AMBIGUOUS":
            ambiguous += 1
            continue

        expected = label != "NO_QUESTION"
        examples.append(
            QuestionExample(
                session_id=gold_row["session_id"],
                utterance_id=utterance_id,
                text=candidates[utterance_id]["text"],
                expected_question=expected,
            )
        )

    metrics = evaluate_question_detector(examples, rule="or")

    return {
        "session_id": next(iter(gold.values()))["session_id"] if gold else None,
        "gap_s": gap_s,
        "gold_rows": len(gold),
        "evaluated_rows": len(examples),
        "ambiguous_rows_excluded": ambiguous,
        "gold_timing_status": sorted({row["timing_status"] for row in gold.values()}),
        "question_metrics": {
            "total": metrics.total,
            "true_positive": metrics.true_positive,
            "true_negative": metrics.true_negative,
            "false_positive": metrics.false_positive,
            "false_negative": metrics.false_negative,
            "precision": metrics.precision,
            "recall": metrics.recall,
            "f1": metrics.f1,
        },
        "boundary_metrics": "NOT_EVALUATED_INDEPENDENTLY",
        "note": (
            "Question labels are manual text review. Utterance times are PROXY; "
            "the session contains no audio/video reference. Boundary metrics "
            "must not be treated as validated by this gold file."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument(
        "--gold",
        type=Path,
        default=Path("sprint2_gold_provisional.csv"),
    )
    parser.add_argument("--gap", type=float, default=0.8)
    args = parser.parse_args()

    report = evaluate(args.candidates, args.gold, args.gap)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
