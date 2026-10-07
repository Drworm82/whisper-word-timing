from pathlib import Path

from sprint2_extract import parse_live_debug_committed, parse_raw_stdout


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


def test_live_debug_replay_uses_recorded_committed_text(tmp_path):
    p = tmp_path / 'live_debug.log'
    p.write_text(
        'VAD_TRANSCRIPTION 0: t0_ms=0.0 t1_ms=30000.0 '
        'window_chars=11 committed_chars=11 partial_segments=0 '
        'committed_horizon_ms=6000.0: Hola mundo.\n'
        'VAD_SEGMENT 0.0: rel_t0_ms=0.0 rel_t1_ms=6000.0 '
        'abs_t0_ms=0.0 abs_t1_ms=6000.0: Hola mundo.\n',
        encoding='utf-8',
    )
    segments = parse_live_debug_committed(p)
    assert len(segments) == 1
    assert segments[0].t0_ms == 0
    assert segments[0].t1_ms == 6000
    assert segments[0].text == 'Hola mundo.'


def test_live_debug_committed_text_uses_matching_vad_timestamps(tmp_path: Path):
    p = tmp_path / "live_debug.log"
    p.write_text(
        "VAD_TRANSCRIPTION 0: t0_ms=0.0 t1_ms=30000.0 "
        "window_chars=11 committed_chars=11 partial_segments=0 "
        "committed_horizon_ms=6000.0: Hola mundo.\n"
        "VAD_TRANSCRIPTION 1: t0_ms=5000.0 t1_ms=35000.0 "
        "window_chars=10 committed_chars=10 partial_segments=0 "
        "committed_horizon_ms=11000.0: ¿Qué pasa?\n"
        "VAD_SEGMENT 0.0: rel_t0_ms=0.0 rel_t1_ms=6000.0 "
        "abs_t0_ms=0.0 abs_t1_ms=6000.0: Hola mundo.\n"
        "VAD_SEGMENT 1.0: rel_t0_ms=6000.0 rel_t1_ms=11000.0 "
        "abs_t0_ms=6000.0 abs_t1_ms=11000.0: ¿Qué pasa?\n",
        encoding="utf-8",
    )

    segments = parse_live_debug_committed(p)

    assert [(s.t0_ms, s.t1_ms, s.text) for s in segments] == [
        (0.0, 6000.0, "Hola mundo."),
        (6000.0, 11000.0, "¿Qué pasa?"),
    ]


def test_stabilize_committed_segments_removes_repeated_boundary():
    from sprint2 import TranscriptSegment
    from sprint2_extract import stabilize_committed_segments

    segments = [
        TranscriptSegment("s1", 0, 2000, "Muy buenas tardes."),
        TranscriptSegment("s1", 2000, 4000, "Muy buenas tardes. Muy buenas tardes."),
        TranscriptSegment("s1", 4000, 6000, "¿Por qué es tan complejo gobernar?"),
    ]

    stable = stabilize_committed_segments(segments)

    assert [s.text for s in stable] == [
        "Muy buenas tardes.",
        "¿Por qué es tan complejo gobernar?",
    ]


def test_stabilize_committed_segments_drops_pathological_repetition():
    from sprint2 import TranscriptSegment
    from sprint2_extract import stabilize_committed_segments

    segments = [
        TranscriptSegment(
            "s1",
            0,
            2000,
            "Gracias. Gracias. Gracias. Gracias. Gracias. Gracias.",
        ),
    ]

    assert stabilize_committed_segments(segments) == []


def test_write_candidates_exports_question_spans(tmp_path: Path):
    from sprint2 import TranscriptSegment
    from sprint2_extract import write_candidates

    output = tmp_path / "candidates.csv"
    segments = [
        TranscriptSegment(
            "s1",
            0,
            12000,
            "Este diplomado busca responder varias preguntas, pero lo más importante, ¿por qué es tan complejo gobernar?",
        ),
    ]

    rows_written, question_rows = write_candidates(output, "s1", segments)

    assert rows_written == 5
    assert len(question_rows) == 5
    assert all(row["question_text"] == "¿por qué es tan complejo gobernar?" for row in question_rows)
    assert all(row["detection_rule"] == "R1" for row in question_rows)
    assert output.exists()
