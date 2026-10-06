from transcribir import VadDeduplicator, longest_prefix_overlap, parse_vad_segment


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
