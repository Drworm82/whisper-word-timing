from datetime import datetime
from pathlib import Path

from metricas_s1 import parse_timestamped_transcript, timestamp_rows


def test_mixed_timestamp_and_plain_lines(tmp_path: Path):
    transcript = tmp_path / "transcript_live.txt"
    transcript.write_text(
        "Gracias.\n"
        "Buenas tardes.\n"
        "[2026-10-05T20:37:40.294-06:00] Gracias.\n"
        "GRACIAS!\n",
        encoding="utf-8",
    )

    rows = parse_timestamped_transcript(transcript)

    assert len(rows) == 4
    assert len(timestamp_rows(rows)) == 1
    assert rows[0][0] is None
    assert rows[2][0] == datetime.fromisoformat("2026-10-05T20:37:40.294-06:00")


def test_parser_preserves_utf8(tmp_path: Path):
    transcript = tmp_path / "transcript_live.txt"
    transcript.write_text(
        "Universidad Nacional Autónoma de México\n"
        "[2026-10-05T20:37:40.294-06:00] Rodríguez León\n",
        encoding="utf-8",
    )

    rows = parse_timestamped_transcript(transcript)

    assert rows[0][1] == "Universidad Nacional Autónoma de México"
    assert rows[1][1] == "Rodríguez León"
