"""Extract real Sprint 1 VAD segments for offline Sprint 2 analysis.

This tool reads session artifacts already present on the user's machine.
It never creates audio or synthetic corpus data.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from sprint2 import GAP_CANDIDATES_S, TranscriptSegment, detect_question, group_utterances
from transcribir import parse_vad_segment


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

    for name in session_names:
        session_dir = args.sessions_root / name
        info = session_inventory(session_dir)
        inventory.append(info)

        raw = session_dir / "raw_stdout.log"
        if not raw.exists():
            info["segments"] = 0
            info["status"] = "NO_RAW_STDOUT"
            continue

        segments = parse_raw_stdout(raw, name)
        info["segments"] = len(segments)
        info["status"] = "OK" if segments else "NO_VAD_SEGMENTS"

        if segments:
            total_rows += write_candidates(
                args.output.with_name(f"{args.output.stem}_{name}{args.output.suffix}"),
                name,
                segments,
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
        },
        ensure_ascii=False,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
