from pathlib import Path

from sprint2_extract import parse_raw_stdout


def test_parse_raw_stdout_converts_vad_segments_to_absolute_time(tmp_path: Path):
    raw = tmp_path / "raw_stdout.log"
    raw.write_text(
        "### Transcription 2 START | t0 = 53451 ms | t1 = 83451 ms\n"
        "[00:00:00.000 --> 00:00:06.000] Hola mundo.\n"
        "### Transcription 2 END\n",
        encoding="utf-8",
    )

    segments = parse_raw_stdout(raw, "s1")
    assert len(segments) == 1
    assert segments[0].session_id == "s1"
    assert segments[0].t0_ms == 53451
    assert segments[0].t1_ms == 59451
    assert segments[0].text == "Hola mundo."
