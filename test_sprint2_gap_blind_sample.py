from pathlib import Path

from sprint2_gap_blind_sample import load_positive_gaps, sample_by_bin


def census(path: Path):
    path.write_text(
        "session_id,gap_index,gap_s,gap_ms,kind,bin,prev_t1_ms,next_t0_ms\n"
        "s,1,0.5,500,POSITIVE_GAP,<0.8s,1000,1500\n"
        "s,2,0.9,900,POSITIVE_GAP,0.8-1.0s,2000,2900\n"
        "s,3,3.2,3200,POSITIVE_GAP,3.0-4.0s,3000,6200\n"
        "s,4,4.5,4500,POSITIVE_GAP,>=4.0s,7000,11500\n"
        "s,5,4.8,4800,POSITIVE_GAP,>=4.0s,12000,16800\n"
        "s,6,5.0,5000,POSITIVE_GAP,>=4.0s,17000,22000\n",
        encoding="utf-8",
    )


def test_load_positive_gaps(tmp_path: Path):
    path = tmp_path / "census.csv"
    census(path)
    assert len(load_positive_gaps(path)) == 6


def test_excluded_indexes_are_not_sampled(tmp_path: Path):
    path = tmp_path / "census.csv"
    census(path)
    rows = load_positive_gaps(path)
    selected = sample_by_bin(
        rows,
        seed=42,
        per_bin=0,
        excluded_gap_indexes={3, 4},
    )
    assert {int(row["gap_index"]) for row in selected} == {1, 2, 5, 6}


def test_seed_is_reproducible(tmp_path: Path):
    path = tmp_path / "census.csv"
    census(path)
    rows = load_positive_gaps(path)
    a = [r["gap_index"] for r in sample_by_bin(rows, seed=42, per_bin=1, excluded_gap_indexes=set())]
    b = [r["gap_index"] for r in sample_by_bin(rows, seed=42, per_bin=1, excluded_gap_indexes=set())]
    assert a == b
