"""Extract real Sprint 1 VAD segments for offline Sprint 2 analysis.

This tool reads session artifacts already present on the user's machine.
It never creates audio or synthetic corpus data.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

from sprint2 import GAP_CANDIDATES_S, TranscriptSegment, detect_question, group_utterances
from transcribir import (
    CommittedSegment,
    VadSegment,
    VadTemporalReconciler,
    is_bad_hallucination,
    parse_vad_segment,
    reconcile_boundary,
)


AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".mp4", ".mkv", ".webm", ".flac", ".aac", ".ogg"}


def parse_raw_stdout(path: Path, session_id: str) -> list[TranscriptSegment]:
    segments: list[TranscriptSegment] = []
    transcription_t0_ms: float | None = None

    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if line.startswith("### Transcription ") and " START | " in line:
            marker = "t0 = "
            start = line.find(marker)
            if start >= 0:
                start += len(marker)
                end = line.find(" ms", start)
                if end >= 0:
                    transcription_t0_ms = float(line[start:end])
            continue

        if line.startswith("### Transcription ") and line.endswith(" END"):
            continue

        if transcription_t0_ms is None:
            continue

        segment = parse_vad_segment(line, transcription_t0_ms)
        if segment is None or not segment.text:
            continue

        segments.append(
            TranscriptSegment(
                session_id=session_id,
                t0_ms=segment.absolute_t0_ms,
                t1_ms=segment.absolute_t1_ms,
                text=segment.text,
            )
        )

    return segments


VAD_DEBUG_TRANSCRIPTION_RE = re.compile(
    r"^VAD_TRANSCRIPTION\s+\d+:\s+t0_ms=([0-9.]+)\s+t1_ms=([0-9.]+)\b"
)
VAD_DEBUG_SEGMENT_RE = re.compile(
    r"^VAD_SEGMENT\s+\d+\.\d+:\s+"
    r"rel_t0_ms=([0-9.]+)\s+rel_t1_ms=([0-9.]+)\s+"
    r"abs_t0_ms=([0-9.]+)\s+abs_t1_ms=([0-9.]+):\s*(.*)$"
)


def parse_live_debug_committed(
    path: Path,
    edge_margin_ms: float = 1500.0,
) -> list[TranscriptSegment]:
    """Reconstruct Sprint 1 committed segments without altering their text.

    Sprint 1's temporal reconciler is the authority for segment timestamps.
    Sprint 2 must not run its boundary text reconciler again because that
    cleanup can remove punctuation that is meaningful to R1 question
    detection. Pathological hallucinations are filtered, but committed
    segment boundaries and punctuation are preserved.
    """
    reconciler = VadTemporalReconciler(edge_margin_ms=edge_margin_ms)
    current_t1_ms: float | None = None
    current_segments: list[VadSegment] = []
    committed: list[CommittedSegment] = []

    def flush_window() -> None:
        nonlocal current_t1_ms, current_segments, committed
        if current_t1_ms is None:
            return
        newly_committed, _ = reconciler.process_window(
            current_segments,
            current_t1_ms,
        )
        committed.extend(newly_committed)
        current_t1_ms = None
        current_segments = []

    for raw_line in path.read_text(
        encoding="utf-8",
        errors="replace",
    ).splitlines():
        line = raw_line.strip()

        transcription = VAD_DEBUG_TRANSCRIPTION_RE.match(line)
        if transcription:
            flush_window()
            current_t1_ms = float(transcription.group(2))
            continue

        segment = VAD_DEBUG_SEGMENT_RE.match(line)
        if segment and current_t1_ms is not None:
            current_segments.append(
                VadSegment(
                    relative_t0_ms=float(segment.group(1)),
                    relative_t1_ms=float(segment.group(2)),
                    absolute_t0_ms=float(segment.group(3)),
                    absolute_t1_ms=float(segment.group(4)),
                    text=segment.group(5).strip(),
                )
            )

    flush_window()

    committed.sort(key=lambda item: (item.t0_ms, item.t1_ms))
    return [
        TranscriptSegment(
            session_id=path.parent.name,
            t0_ms=segment.t0_ms,
            t1_ms=segment.t1_ms,
            text=segment.text.strip(),
        )
        for segment in committed
        if segment.text.strip() and not is_bad_hallucination(segment.text)
    ]


def stabilize_committed_segments(segments: list[TranscriptSegment]) -> list[TranscriptSegment]:
    """Apply Sprint 1 text cleanup to the committed timeline."""
    ordered = sorted(segments, key=lambda item: (item.t0_ms, item.t1_ms))
    stable: list[TranscriptSegment] = []
    for segment in ordered:
        text = segment.text.strip()
        if not text or is_bad_hallucination(text):
            continue
        current = TranscriptSegment(segment.session_id, segment.t0_ms, segment.t1_ms, text)
        if not stable:
            stable.append(current)
            continue
        previous = stable[-1]
        previous_text, current_text = reconcile_boundary(previous.text, current.text)
        if previous_text != previous.text:
            stable[-1] = TranscriptSegment(previous.session_id, previous.t0_ms, previous.t1_ms, previous_text)
        if current_text.strip():
            stable.append(TranscriptSegment(current.session_id, current.t0_ms, current.t1_ms, current_text.strip()))
    return stable

def session_inventory(session_dir: Path) -> dict:
    files = sorted(p for p in session_dir.rglob("*") if p.is_file())
    audio = [p for p in files if p.suffix.casefold() in AUDIO_EXTENSIONS]
    raw = session_dir / "raw_stdout.log"
    transcript = session_dir / "transcript_live.txt"

    return {
        "session_id": session_dir.name,
        "path": str(session_dir),
        "exists": session_dir.is_dir(),
        "file_count": len(files),
        "raw_stdout": raw.exists(),
        "transcript_live": transcript.exists(),
        "audio_files": [str(p) for p in audio],
        "audio_reference": "AVAILABLE" if audio else "UNAVAILABLE",
    }


def write_candidates(
    output: Path,
    session_id: str,
    segments: list[TranscriptSegment],
) -> int:
    rows = []
    for gap_s in GAP_CANDIDATES_S:
        utterances = group_utterances(segments, gap_s=gap_s)
        for utterance in utterances:
            detection = detect_question(utterance.text)
            rows.append(
                {
                    "session_id": session_id,
                    "gap_s": gap_s,
                    "utterance_id": f"{session_id}:{gap_s}:{utterance.index}",
                    "t0_ms": utterance.t0_ms,
                    "t1_ms": utterance.t1_ms,
                    "trigger_ms": utterance.trigger_ms,
                    "r1": detection.r1,
                    "r2": detection.r2,
                    "heuristic_question": detection.is_question,
                    "gold_question_label": "",
                    "gold_type": "",
                    "ambiguous": "",
                    "notes": "",
                    "text": utterance.text,
                }
            )

    output.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "session_id", "gap_s", "utterance_id", "t0_ms", "t1_ms",
        "trigger_ms", "r1", "r2", "heuristic_question",
        "gold_question_label", "gold_type", "ambiguous", "notes", "text",
    ]
    with output.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)



def summarize_candidates(rows: list[dict]) -> dict:
    """Return deterministic offline diagnostics for every candidate gap."""
    from statistics import median

    by_gap: dict[float, list[dict]] = {}
    for row in rows:
        by_gap.setdefault(float(row["gap_s"]), []).append(row)

    report: dict[str, object] = {"gaps": {}}
    for gap, gap_rows in sorted(by_gap.items()):
        durations = [
            (float(r["t1_ms"]) - float(r["t0_ms"])) / 1000.0
            for r in gap_rows
        ]
        questions_r1 = sum(r["r1"] == "1" for r in gap_rows)
        questions_r2 = sum(r["r2"] == "1" for r in gap_rows)
        report["gaps"][str(gap)] = {
            "utterances": len(gap_rows),
            "duration_s": {
                "min": min(durations) if durations else 0.0,
                "median": median(durations) if durations else 0.0,
                "max": max(durations) if durations else 0.0,
            },
            "r1_count": questions_r1,
            "r2_count": questions_r2,
            "question_count_or": sum(
                r["heuristic_question"] == "1" for r in gap_rows
            ),
            "long_utterances_ge_30s": sum(d >= 30.0 for d in durations),
        }
    return report


def load_candidate_rows(path: Path) -> list[dict]:
    import csv

    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))

def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare Sprint 2 offline candidates.")
    parser.add_argument("--sessions-root", type=Path, default=Path("sessions"))
    parser.add_argument("--session", action="append", dest="sessions")
    parser.add_argument("--output", type=Path, default=Path("sprint2_working.csv"))
    parser.add_argument("--inventory-output", type=Path, default=Path("sprint2_inventory.json"))
    args = parser.parse_args()

    session_names = args.sessions
    if not session_names:
        session_names = [
            p.name for p in sorted(args.sessions_root.iterdir())
            if p.is_dir()
        ] if args.sessions_root.exists() else []

    inventory = []
    total_rows = 0
    all_rows: list[dict] = []

    for name in session_names:
        session_dir = args.sessions_root / name
        info = session_inventory(session_dir)
        inventory.append(info)

        raw = session_dir / "raw_stdout.log"
        debug = session_dir / "live_debug.log"

        info["raw_stdout"] = raw.exists()
        info["live_debug"] = debug.exists()

        if not debug.exists():
            info["segments"] = 0
            info["status"] = "NO_LIVE_DEBUG"
            continue

        segments = parse_live_debug_committed(debug)
        info["segments"] = len(segments)
        info["status"] = "OK_COMMITTED_REPLAY" if segments else "NO_COMMITTED_SEGMENTS"

        if segments:
            candidate_path = args.output.with_name(f"{args.output.stem}_{name}{args.output.suffix}")
            rows_written = write_candidates(
                candidate_path,
                name,
                segments,
            )
            total_rows += rows_written
            all_rows.extend(load_candidate_rows(candidate_path))

    diagnostics = summarize_candidates(all_rows)
    diagnostics_path = args.output.with_name("sprint2_diagnostics.json")
    diagnostics_path.write_text(
        json.dumps(diagnostics, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    args.inventory_output.write_text(
        json.dumps(
            {
                "sessions": inventory,
                "candidate_rows_written": total_rows,
                "gap_candidates_s": list(GAP_CANDIDATES_S),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(json.dumps(
        {
            "sessions": len(inventory),
            "candidate_rows_written": total_rows,
            "inventory": str(args.inventory_output),
            "diagnostics": str(diagnostics_path),
        },
        ensure_ascii=False,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
