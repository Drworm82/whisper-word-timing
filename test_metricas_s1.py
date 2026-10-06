from pathlib import Path
from datetime import datetime

from metricas_s1 import parse_timestamped_transcript


def test_split_timestamp_is_reconstructed_as_one_record(tmp_path: Path):
    transcript = tmp_path / "transcript_live.txt"
    transcript.write_text(
        "[2026-10-05T20:37:40.294\n"
        "-06:00] Gracias.\n",
        encoding="utf-8",
    )
    rows = parse_timestamped_transcript(transcript)
    assert rows == [(datetime.fromisoformat("2026-10-05T20:37:40.294-06:00"), "Gracias.")]


def test_normal_timestamp_still_parses(tmp_path: Path):
    transcript = tmp_path / "transcript_live.txt"
    transcript.write_text("[2026-10-05T20:37:40.294-06:00] Gracias.\n", encoding="utf-8")
    rows = parse_timestamped_transcript(transcript)
    assert rows == [(datetime.fromisoformat("2026-10-05T20:37:40.294-06:00"), "Gracias.")]


def test_unrelated_adjacent_lines_are_not_joined(tmp_path: Path):
    transcript = tmp_path / "transcript_live.txt"
    transcript.write_text(
        "[2026-10-05T20:37:40.294\n"
        "texto que no es un offset\n",
        encoding="utf-8",
    )
    rows = parse_timestamped_transcript(transcript)
    assert rows == [
        (None, "[2026-10-05T20:37:40.294"),
        (None, "texto que no es un offset"),
    ]


def test_timestamp_with_nuls_still_parses(tmp_path: Path):
    transcript = tmp_path / "transcript_live.txt"
    transcript.write_text(
        "\\x00" * 28 + "[2026-10-05T20:37:40.294-06:00] Gracias.\\n",
        encoding="utf-8",
    )
    rows = parse_timestamped_transcript(transcript)
    assert rows == [(datetime.fromisoformat("2026-10-05T20:37:40.294-06:00"), "Gracias.")]
