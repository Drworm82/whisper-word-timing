from sprint2 import (
    GAP_CANDIDATES_S,
    GoldUtterance,
    QuestionExample,
    TranscriptSegment,
    detect_question,
    evaluate_question_detector,
    evaluate_utterance_boundaries,
    group_utterances,
    extract_question_candidates,
    Utterance,
)


def seg(session, t0, t1, text):
    return TranscriptSegment(session, t0, t1, text)


def test_gap_strictly_below_threshold_stays_in_same_utterance():
    result = group_utterances(
        [
            seg("s1", 0, 1000, "hola"),
            seg("s1", 1799, 2500, "mundo"),
        ],
        gap_s=0.8,
    )
    assert len(result) == 1
    assert result[0].text == "hola mundo"
    assert result[0].trigger_ms == 3300


def test_gap_exactly_at_threshold_closes_previous_utterance():
    result = group_utterances(
        [
            seg("s1", 0, 1000, "hola"),
            seg("s1", 1800, 2500, "mundo"),
        ],
        gap_s=0.8,
    )
    assert len(result) == 2
    assert result[0].trigger_ms == 1800
    assert result[1].trigger_ms == 3300


def test_gap_above_threshold_closes_previous_utterance():
    result = group_utterances(
        [
            seg("s1", 0, 1000, "uno"),
            seg("s1", 2501, 3000, "dos"),
        ],
        gap_s=1.5,
    )
    assert len(result) == 2


def test_multiple_sessions_never_merge():
    result = group_utterances(
        [
            seg("a", 0, 1000, "primera"),
            seg("b", 1000, 2000, "segunda"),
        ],
        gap_s=3.0,
    )
    assert [(x.session_id, x.text) for x in result] == [
        ("a", "primera"),
        ("b", "segunda"),
    ]


def test_empty_segments_are_ignored():
    result = group_utterances(
        [
            seg("s1", 0, 1000, "   "),
            seg("s1", 1100, 2000, "texto"),
        ],
        gap_s=1.0,
    )
    assert len(result) == 1
    assert result[0].text == "texto"


def test_all_gap_candidates_are_explicit():
    assert GAP_CANDIDATES_S == (0.8, 1.0, 1.5, 2.0, 3.0)


def test_r1_detects_question_marks():
    result = detect_question("¿Qué hora es?")
    assert result.r1 is True
    assert result.r2 is True
    assert result.is_question is True


def test_r2_detects_accented_and_unaccented_interrogatives():
    assert detect_question("Qué hacemos ahora").r2 is True
    assert detect_question("Que hacemos ahora").r2 is False
    assert detect_question("Por qué ocurrió").r2 is True
    assert detect_question("Por que ocurrió").r2 is True
    assert detect_question("Cómo funciona").r2 is True
    assert detect_question("Como funciona").r2 is True
    # "que" without punctuation is too ambiguous for R2.
    assert detect_question("que han contribuido a este esfuerzo").r2 is False


def test_r2_requires_interrogative_at_start():
    assert detect_question("La respuesta es cómo funciona").r2 is False


def test_r1_and_r2_are_evaluated_independently():
    result = detect_question("La respuesta es ¿cómo funciona?")
    assert result.r1 is True
    assert result.r2 is False
    assert result.is_question is True


def make_utterance(text, t0=0, t1=10000):
    return Utterance(
        session_id="s1",
        index=0,
        t0_ms=t0,
        t1_ms=t1,
        trigger_ms=t1 + 800,
        segments=(seg("s1", t0, t1, text),),
        text=text,
    )


def test_extract_question_from_middle_of_long_utterance():
    utterance = make_utterance(
        "El contexto es importante. Lo más importante, ¿por qué es tan complejo gobernar?"
    )
    candidates = extract_question_candidates(utterance)
    assert len(candidates) == 1
    assert candidates[0].text == "¿por qué es tan complejo gobernar?"
    assert candidates[0].detection_rule == "R1"
    assert candidates[0].t0_ms == 0
    assert candidates[0].t1_ms == 10000


def test_extract_multiple_explicit_questions():
    utterance = make_utterance("¿Qué pasó? Y después, ¿cómo seguimos?")
    candidates = extract_question_candidates(utterance)
    assert [c.text for c in candidates] == ["¿Qué pasó?", "¿cómo seguimos?"]
    assert all(c.detection_rule == "R1" for c in candidates)


def test_extract_leading_r2_question_without_question_marks():
    utterance = make_utterance("Cómo funciona este sistema en la práctica")
    candidates = extract_question_candidates(utterance)
    assert len(candidates) == 1
    assert candidates[0].text == "Cómo funciona este sistema en la práctica"
    assert candidates[0].detection_rule == "R2"


def test_extract_does_not_turn_embedded_unaccented_que_into_question():
    utterance = make_utterance(
        "Los coordinadores dijeron que han contribuido a este esfuerzo."
    )
    assert extract_question_candidates(utterance) == []


def test_question_metrics_cover_tp_fp_fn():
    examples = [
        QuestionExample("s1", "1", "¿Qué hora es?", True),
        QuestionExample("s1", "2", "Qué hacemos", True),
        QuestionExample("s1", "3", "La clase empieza ahora.", False),
        QuestionExample("s1", "4", "¿Gracias?", False),
    ]
    metrics = evaluate_question_detector(examples, rule="or")
    assert metrics.true_positive == 2
    assert metrics.true_negative == 1
    assert metrics.false_positive == 1
    assert metrics.false_negative == 0
    assert metrics.precision == 2 / 3
    assert metrics.recall == 1.0


def test_utterance_boundary_metrics_are_reproducible():
    predicted = group_utterances(
        [
            seg("s1", 0, 1000, "uno"),
            seg("s1", 2500, 3000, "dos"),
        ],
        gap_s=1.0,
    )
    gold = [
        GoldUtterance("s1", "g1", 0, 1000),
        GoldUtterance("s1", "g2", 2500, 3000),
    ]
    metrics = evaluate_utterance_boundaries(
        predicted, gold, boundary_tolerance_ms=0
    )
    assert metrics.gold_count == 2
    assert metrics.predicted_count == 2
    assert metrics.correctly_delimited == 2
    assert metrics.premature_cuts == 0
    assert metrics.incorrect_merges == 0
    assert metrics.duplicates == 0


def test_utterance_boundary_metrics_detect_merge():
    predicted = group_utterances(
        [
            seg("s1", 0, 1000, "uno"),
            seg("s1", 1500, 2000, "dos"),
        ],
        gap_s=1.0,
    )
    gold = [
        GoldUtterance("s1", "g1", 0, 1000),
        GoldUtterance("s1", "g2", 1500, 2000),
    ]
    metrics = evaluate_utterance_boundaries(
        predicted, gold, boundary_tolerance_ms=0
    )
    assert metrics.incorrect_merges == 1
    assert metrics.correctly_delimited == 0


def test_utterance_latency_proxy_is_trigger_after_end():
    result = group_utterances(
        [seg("s1", 0, 1000, "pregunta")],
        gap_s=1.5,
    )
    assert result[0].trigger_ms == 2500
