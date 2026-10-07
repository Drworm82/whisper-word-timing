"""Audit manually reviewed inter-segment gaps against Sprint 2 G candidates.

This is a boundary-event audit, not a replacement for the full utterance gold
evaluation. It reports whether each reviewed gap would be cut by each G.

Input CSV columns:
session_id,gap_t0_ms,gap_t1_ms,human_label,timing_status,case_id

human_label: INTERNAL_PAUSE or SPEAKER_CHANGE
timing_status: EXACT or APPROXIMATE

For APPROXIMATE rows the script reports the classification but does not include
them in quantitative accuracy totals.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from sprint2 import GAP_CANDIDATES_S


def load_cases(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    required = {
        "session_id",
        "gap_t0_ms",
        "gap_t1_ms",
        "human_label",
        "timing_status",
        "case_id",
    }
    missing = required - set(rows[0]) if rows else required
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    for row in rows:
        if row["human_label"] not in {"INTERNAL_PAUSE", "SPEAKER_CHANGE"}:
            raise ValueError(f"Invalid human_label: {row['human_label']!r}")
        if row["timing_status"] not in {"EXACT", "APPROXIMATE"}:
            raise ValueError(f"Invalid timing_status: {row['timing_status']!r}")
        row["gap_t0_ms"] = float(row["gap_t0_ms"])
        row["gap_t1_ms"] = float(row["gap_t1_ms"])
    return rows


def evaluate(cases: list[dict]) -> dict:
    results = []
    for case in cases:
        gap_ms = case["gap_t1_ms"] - case["gap_t0_ms"]
        per_g = {}
        for g in GAP_CANDIDATES_S:
            cuts = gap_ms >= g * 1000.0
            # For a true internal pause, a cut is a premature-cut risk.
            # For a true speaker change, not cutting is a merge risk.
            if case["human_label"] == "INTERNAL_PAUSE":
                outcome = "PREMATURE_CUT" if cuts else "KEEP_TOGETHER"
            else:
                outcome = "CORRECT_BOUNDARY" if cuts else "INCORRECT_MERGE"
            per_g[str(g)] = {
                "cuts_gap": cuts,
                "outcome": outcome,
            }
        results.append(
            {
                "case_id": case["case_id"],
                "gap_ms": gap_ms,
                "human_label": case["human_label"],
                "timing_status": case["timing_status"],
                "per_g": per_g,
            }
        )

    exact = [r for r in results if r["timing_status"] == "EXACT"]
    summary = {}
    for g in GAP_CANDIDATES_S:
        key = str(g)
        tp = fp = fn = tn = 0
        for r in exact:
            predicted_cut = r["per_g"][key]["cuts_gap"]
            actual_boundary = r["human_label"] == "SPEAKER_CHANGE"
            if predicted_cut and actual_boundary:
                tp += 1
            elif predicted_cut and not actual_boundary:
                fp += 1
            elif not predicted_cut and actual_boundary:
                fn += 1
            else:
                tn += 1
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        summary[key] = {
            "exact_cases": len(exact),
            "tp_correct_boundary": tp,
            "fp_premature_cut": fp,
            "fn_incorrect_merge": fn,
            "tn_keep_together": tn,
            "precision": precision,
            "recall": recall,
            "f1": f1,
        }

    return {
        "cases": results,
        "summary_exact_only": summary,
        "note": (
            "This evaluates only manually reviewed gap events. It is not a "
            "complete utterance-boundary gold evaluation."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gold", type=Path, required=True)
    args = parser.parse_args()

    import json
    print(json.dumps(evaluate(load_cases(args.gold)), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
