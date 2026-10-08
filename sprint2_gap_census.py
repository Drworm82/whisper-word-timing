"""Census consecutive committed-segment gaps for Sprint 2 boundary audit.

Descriptive experiment tool only. It does not change the detector, G values,
gold labels, or utterance grouping.
"""
from __future__ import annotations
import argparse, csv, json
from pathlib import Path
from sprint2_extract import parse_live_debug_committed
from transcribir import is_bad_hallucination

BIN_LABELS = ("<0.8s","0.8-1.0s","1.0-1.5s","1.5-2.0s","2.0-3.0s","3.0-4.0s",">=4.0s")

def gap_bin(gap_s: float) -> str:
    if gap_s < 0: return "OVERLAP"
    if gap_s < 0.8: return "<0.8s"
    if gap_s < 1.0: return "0.8-1.0s"
    if gap_s < 1.5: return "1.0-1.5s"
    if gap_s < 2.0: return "1.5-2.0s"
    if gap_s < 3.0: return "2.0-3.0s"
    if gap_s < 4.0: return "3.0-4.0s"
    return ">=4.0s"

def census_segments(session_id: str, segments: list) -> list[dict]:
    ordered = sorted(segments, key=lambda s: (s.t0_ms, s.t1_ms))
    rows = []
    for index, (previous, current) in enumerate(zip(ordered, ordered[1:]), start=1):
        gap_ms = float(current.t0_ms) - float(previous.t1_ms)
        rows.append({
            "session_id": session_id, "gap_index": index,
            "prev_t0_ms": previous.t0_ms, "prev_t1_ms": previous.t1_ms,
            "next_t0_ms": current.t0_ms, "next_t1_ms": current.t1_ms,
            "gap_ms": gap_ms, "gap_s": gap_ms / 1000.0,
            "kind": "OVERLAP" if gap_ms < 0 else "POSITIVE_GAP",
            "bin": gap_bin(gap_ms / 1000.0),
            "prev_text": previous.text, "next_text": current.text,
        })
    return rows

def summarize(rows: list[dict]) -> dict:
    counts = {label: 0 for label in BIN_LABELS}
    counts["OVERLAP"] = 0
    for row in rows: counts[row["kind"] if row["kind"] == "OVERLAP" else row["bin"]] += 1
    positive = [r for r in rows if r["kind"] == "POSITIVE_GAP"]
    return {
        "total_intervals": len(rows),
        "positive_gaps": len(positive),
        "overlaps": sum(r["kind"] == "OVERLAP" for r in rows),
        "counts_by_positive_gap_bin": {label: sum(r["bin"] == label for r in positive) for label in BIN_LABELS},
    }

def write_csv(path: Path, rows: list[dict]) -> None:
    fields = ["session_id","gap_index","prev_t0_ms","prev_t1_ms","next_t0_ms",
              "next_t1_ms","gap_ms","gap_s","kind","bin","prev_text","next_text"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

def main() -> int:
    parser = argparse.ArgumentParser(description="Census all consecutive committed-segment intervals.")
    parser.add_argument("--session", required=True)
    parser.add_argument("--sessions-root", type=Path, default=Path("sessions"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--summary-output", type=Path)
    args = parser.parse_args()
    debug = args.sessions_root / args.session / "live_debug.log"
    if not debug.exists(): raise SystemExit(f"Missing live_debug.log: {debug}")
    segments = [s for s in parse_live_debug_committed(debug)
                 if s.text.strip() and not is_bad_hallucination(s.text)]
    rows = census_segments(args.session, segments)
    summary = {"session_id": args.session, "source": str(debug),
               "segments_used": len(segments), **summarize(rows)}
    output = args.output or Path(f"sprint2_gap_census_{args.session}.csv")
    summary_output = args.summary_output or Path(f"sprint2_gap_census_summary_{args.session}.json")
    write_csv(output, rows)
    summary_output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"csv_written: {output}")
    print(f"summary_written: {summary_output}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
