from transcribir import VadDeduplicator, VadSegment, VadTemporalReconciler, longest_prefix_overlap, parse_vad_segment


def test_vad_removes_repeated_prefix_from_sliding_window():
    d = VadDeduplicator()
    first = d.emit_new(
        "Muy buenas tardes. La Universidad Nacional Autónoma de México, "
        "a través del Programa Universitario de Gobierno, la Facultad de Economía."
    )
    second = d.emit_new(
        "La Universidad Nacional Autónoma de México, a través del Programa "
        "Universitario de Gobierno, la Facultad de Economía y las Facultades "
        "de Contaduría y Administración."
    )
    assert first.startswith("Muy buenas tardes.")
    assert second == "y las Facultades de Contaduría y Administración."


def test_vad_handles_prefix_that_started_inside_previous_window():
    d = VadDeduplicator()
    d.emit_new(
        "Muy buenas tardes. La Universidad Nacional Autónoma de México, a través "
        "del Programa Universitario de Gobierno, la Facultad de Economía y las "
        "Facultades de Contaduría y Administración, Ciencias Políticas y Sociales."
    )
    second = d.emit_new(
        "México a través del Programa Universitario de Gobierno, la Facultad de "
        "Economía y las Facultades de Contaduría y Administración, Ciencias "
        "Políticas y Sociales, Derecho, Filosofía y Letras."
    )
    assert second == "Derecho, Filosofía y Letras."


def test_vad_keeps_new_utterance_when_no_overlap_exists():
    d = VadDeduplicator()
    d.emit_new("Presiden este acto la maestra Lorena Rodríguez León.")
    second = d.emit_new("Muchas gracias, muy buenas tardes a todos y a todas.")
    assert second == "Muchas gracias, muy buenas tardes a todos y a todas."


def test_longest_prefix_overlap_requires_meaningful_sequence():
    assert longest_prefix_overlap("hola mundo prueba final", "mundo prueba final nueva frase") == 3
    assert longest_prefix_overlap("hola mundo", "mundo nuevo") == 0


def test_vad_uses_recent_history_when_previous_window_is_bad():
    d = VadDeduplicator()
    d.emit_new("Muy buenas tardes. La Universidad Nacional Autónoma de México, a través del Programa Universitario de Gobierno.")
    d.emit_new("y y y y y")
    second = d.emit_new(
        "Muy buenas tardes. La Universidad Nacional Autónoma de México, a través "
        "del Programa Universitario de Gobierno, la Facultad de Economía."
    )
    assert second == "la Facultad de Economía."


def test_vad_suppresses_pathological_single_word_repetition():
    d = VadDeduplicator()
    assert d.emit_new("y y y y y") == ""


def test_vad_does_not_match_an_interior_occurrence_as_boundary():
    d = VadDeduplicator()
    d.emit_new(
        "Muy buenas tardes. La Universidad Nacional Autónoma de México, a través "
        "del Programa Universitario de Gobierno, la Facultad de Economía y las "
        "Facultades de Contaduría y Administración."
    )
    second = d.emit_new(
        "La Facultad de Economía y las Facultades de Contaduría y Administración, "
        "Ciencias Políticas y Sociales."
    )
    assert second == "Ciencias Políticas y Sociales."


def test_vad_deduplicates_against_committed_suffix_not_just_previous_window():
    d = VadDeduplicator()
    assert d.emit_new("así como la Facultad de Estudios Superiores Acatlán.") == "así como la Facultad de Estudios Superiores Acatlán."
    assert d.emit_new(
        "así como la Facultad de Estudios Superiores Acatlán, y la Facultad de Estudios Superiores Acatlán,"
    ) == "y la Facultad de Estudios Superiores Acatlán,"
    assert d.emit_new(
        "así como la Facultad de Estudios Superiores Acatlán, se honran con la presencia de todas y todos ustedes."
    ) == "se honran con la presencia de todas y todos ustedes."


def test_vad_dedup_does_not_delete_when_no_committed_suffix_match():
    d = VadDeduplicator()
    d.emit_new("La Facultad de Economía y las Facultades de Contaduría y Administración.")
    assert d.emit_new(
        "La Facultad de Economía y además tenemos un anuncio nuevo."
    ) == "La Facultad de Economía y además tenemos un anuncio nuevo."


def test_parse_vad_segment_converts_relative_timestamp_to_absolute():
    segment = parse_vad_segment(
        "[00:00:03.841 --> 00:00:08.250] así como la Facultad de Economía.",
        17627.0,
    )
    assert segment is not None
    assert segment.relative_t0_ms == 3841.0
    assert segment.relative_t1_ms == 8250.0
    assert segment.absolute_t0_ms == 21468.0
    assert segment.absolute_t1_ms == 25877.0
    assert segment.text == "así como la Facultad de Economía."


def test_parse_vad_segment_rejects_non_segment_line():
    assert parse_vad_segment("### Transcription 4 END", 17627.0) is None


def test_temporal_reconciler_commits_segments_away_from_window_edge():
    r = VadTemporalReconciler(edge_margin_ms=1500)
    segments = [
        VadSegment(0, 5000, 50000, 55000, "segmento estable"),
        VadSegment(5000, 28600, 55000, 78600, "segmento de borde"),
    ]
    committed, partial = r.process_window(segments, 80000)
    assert [s.text for s in committed] == ["segmento estable"]
    assert [s.text for s in partial] == ["segmento de borde"]
    assert r.committed_horizon_ms == 55000


def test_temporal_reconciler_does_not_reemit_already_committed_audio():
    r = VadTemporalReconciler(edge_margin_ms=1500)
    first = [VadSegment(0, 5000, 50000, 55000, "uno")]
    committed, _ = r.process_window(first, 80000)
    assert [s.text for s in committed] == ["uno"]

    repeated = [VadSegment(0, 5000, 50000, 55000, "uno revisado")]
    committed, partial = r.process_window(repeated, 90000)
    assert committed == []
    assert partial == []
    assert [s.text for s in r.committed] == ["uno"]


def test_temporal_reconciler_uses_absolute_time_across_nonconsecutive_windows():
    r = VadTemporalReconciler(edge_margin_ms=1500)
    first = [VadSegment(0, 5000, 0, 5000, "primero")]
    second = [VadSegment(0, 5000, 53451, 58451, "segundo")]
    committed, _ = r.process_window(first, 30000)
    assert [s.text for s in committed] == ["primero"]
    committed, _ = r.process_window(second, 83451)
    assert [s.text for s in committed] == ["segundo"]


def test_temporal_reconciler_preserves_partial_prefix_across_overlapping_window():
    r = VadTemporalReconciler(edge_margin_ms=1500)
    first = [
        VadSegment(0, 29000, 421901, 450901, "prefijo provisional completo"),
    ]
    committed, partial = r.process_window(first, 450901)
    assert committed == []
    assert [s.text for s in partial] == ["prefijo provisional completo"]

    # The next Whisper window begins inside the old provisional segment.
    # It must not erase the uncovered 421901-442734 prefix.
    second = [
        VadSegment(0, 8840, 442734, 451574, "cola revisada"),
    ]
    committed, partial = r.process_window(second, 451574)
    assert committed == []
    assert [s.text for s in partial] == ["prefijo provisional completo"]

    # Once the old segment is safely outside the edge margin, it can commit.
    third = [
        VadSegment(0, 30000, 451000, 481000, "continuación"),
    ]
    committed, partial = r.process_window(third, 481000)
    assert [s.text for s in committed] == [
        "prefijo provisional completo",
    ]
    assert [s.text for s in partial] == ["continuación"]


def test_temporal_reconciler_replaces_pending_when_new_hypothesis_covers_full_interval():
    r = VadTemporalReconciler(edge_margin_ms=1500)
    first = [
        VadSegment(0, 20000, 50000, 70000, "hipótesis vieja"),
    ]
    committed, partial = r.process_window(first, 70000)
    assert committed == []
    assert [s.text for s in partial] == ["hipótesis vieja"]

    revised = [
        VadSegment(0, 22000, 49000, 71000, "hipótesis revisada"),
    ]
    committed, partial = r.process_window(revised, 70000)
    assert committed == []
    assert [s.text for s in partial] == ["hipótesis revisada"]

    final = [
        VadSegment(0, 22000, 49000, 71000, "hipótesis revisada"),
    ]
    committed, partial = r.process_window(final, 73000)
    assert [s.text for s in committed] == ["hipótesis revisada"]
    assert partial == []


def test_temporal_reconciler_keeps_pending_when_new_window_has_only_tail_overlap():
    r = VadTemporalReconciler(edge_margin_ms=1500)
    first = [
        VadSegment(0, 20000, 50000, 70000, "segmento original"),
    ]
    r.process_window(first, 70000)

    tail_only = [
        VadSegment(0, 10000, 65000, 75000, "solo cola"),
    ]
    committed, partial = r.process_window(tail_only, 75000)

    assert committed == []
    assert [s.text for s in partial] == ["segmento original"]
    assert [s.text for s in r.committed] == []


def test_temporal_reconciler_preserves_pending_across_nonconsecutive_windows():
    r = VadTemporalReconciler(edge_margin_ms=1500)
    first = [
        VadSegment(0, 10000, 100000, 110000, "segmento pendiente"),
    ]
    committed, partial = r.process_window(first, 110000)
    assert committed == []
    assert [s.text for s in partial] == ["segmento pendiente"]

    later = [
        VadSegment(0, 10000, 150000, 160000, "segmento posterior"),
    ]
    committed, partial = r.process_window(later, 162000)
    assert [s.text for s in committed] == [
        "segmento pendiente",
        "segmento posterior",
    ]
    assert partial == []

def test_temporal_reconciler_resolves_pending_segment_crossing_committed_horizon():
    r = VadTemporalReconciler(edge_margin_ms=1500)

    # The stable horizon lands inside the next Whisper segment.
    committed, _ = r.process_window(
        [
            VadSegment(
                0, 9475,
                216011, 225486,
                "palabra uno dos tres",
            )
        ],
        226986,
    )
    assert [s.text for s in committed] == ["palabra uno dos tres"]
    assert r.committed_horizon_ms == 225486

    # This is the shape observed in the real VAD log: the new hypothesis
    # starts slightly before the stable horizon and extends beyond it.
    pending, partial = r.process_window(
        [
            VadSegment(
                0, 29500,
                223424, 252924,
                "uno dos tres cuatro cinco seis",
            ),
        ],
        253424,
    )
    assert pending == []
    assert [s.text for s in partial] == ["uno dos tres cuatro cinco seis"]

    # A later window overlaps only the tail. The old provisional segment must
    # not remain blocked forever; its repeated prefix is reconciled against
    # the committed transcript and its new suffix is committed.
    committed, partial = r.process_window(
        [
            VadSegment(
                0, 22140,
                250407, 272547,
                "cinco seis siete ocho nueve",
            ),
        ],
        280407,
    )
    assert [s.text for s in committed] == ["cuatro cinco seis"]
    assert r.committed_horizon_ms == 252924
    assert partial == []
\n