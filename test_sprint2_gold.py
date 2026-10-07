from pathlib import Path

from sprint2_evaluate import evaluate, load_gold


ROOT = Path(__file__).parent


def test_provisional_gold_has_47_rows_and_one_question():
    gold = load_gold(ROOT / "sprint2_gold_provisional.csv", 0.8)
    assert len(gold) == 47
    labels = [row["question_label"] for row in gold.values()]
    assert labels.count("Q_INFO") == 1
    assert labels.count("NO_QUESTION") == 46
    assert all(row["timing_status"] == "PROXY" for row in gold.values())


def test_provisional_gold_evaluates_question_detector():
    candidate = ROOT / "sprint2_gold_provisional.csv"

    # Build a minimal candidate CSV from the gold rows. This test validates
    # the evaluator contract without requiring the local session artifacts.
    rows = list(__import__("csv").DictReader(
        candidate.open("r", encoding="utf-8-sig", newline="")
    ))
    candidate_path = ROOT / "_test_sprint2_candidates.csv"
    try:
        fields = [
            "session_id", "gap_s", "utterance_id", "t0_ms", "t1_ms",
            "trigger_ms", "r1", "r2", "heuristic_question",
            "question_candidate_count", "text",
        ]
        with candidate_path.open("w", encoding="utf-8", newline="") as handle:
            writer = __import__("csv").DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                is_question = row["question_label"] != "NO_QUESTION"
                writer.writerow({
                    "session_id": row["session_id"],
                    "gap_s": row["gap_s"],
                    "utterance_id": row["utterance_id"],
                    "t0_ms": row["t0_ms"],
                    "t1_ms": row["t1_ms"],
                    "trigger_ms": row["t1_ms"],
                    "r1": str(is_question),
                    "r2": "False",
                    "heuristic_question": str(is_question),
                    "question_candidate_count": "1" if is_question else "0",
                    "text": "¿por qué es tan complejo gobernar?" if is_question else "Texto sin pregunta.",
                })

        report = evaluate(
            candidate_path,
            ROOT / "sprint2_gold_provisional.csv",
            0.8,
        )
        metrics = report["question_metrics"]
        assert metrics["true_positive"] == 1
        assert metrics["false_positive"] == 0
        assert metrics["false_negative"] == 0
        assert metrics["precision"] == 1.0
        assert metrics["recall"] == 1.0
        assert metrics["f1"] == 1.0
        assert report["boundary_metrics"] == "NOT_EVALUATED_INDEPENDENTLY"
    finally:
        candidate_path.unlink(missing_ok=True)
