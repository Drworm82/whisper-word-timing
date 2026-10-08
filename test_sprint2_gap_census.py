from sprint2_gap_census import gap_bin, census_segments

def test_gap_bin_boundaries():
    assert gap_bin(0.799) == "<0.8s"
    assert gap_bin(0.8) == "0.8-1.0s"
    assert gap_bin(0.999) == "0.8-1.0s"
    assert gap_bin(1.0) == "1.0-1.5s"
    assert gap_bin(1.5) == "1.5-2.0s"
    assert gap_bin(2.0) == "2.0-3.0s"
    assert gap_bin(3.0) == "3.0-4.0s"
    assert gap_bin(4.0) == ">=4.0s"

def test_negative_gap_is_overlap():
    assert gap_bin(-0.001) == "OVERLAP"

def test_census_segments_lists_consecutive_gaps():
    from sprint2 import TranscriptSegment
    segments = [
        TranscriptSegment("s1", 0, 1000, "uno"),
        TranscriptSegment("s1", 1800, 3000, "dos"),
        TranscriptSegment("s1", 6000, 7000, "tres"),
    ]
    rows = census_segments("s1", segments)
    assert [(r["gap_ms"], r["bin"], r["kind"]) for r in rows] == [
        (800.0, "0.8-1.0s", "POSITIVE_GAP"),
        (3000.0, "3.0-4.0s", "POSITIVE_GAP"),
    ]
    assert rows[0]["prev_text"] == "uno"
    assert rows[0]["next_text"] == "dos"

def test_census_marks_overlap_separately():
    from sprint2 import TranscriptSegment
    segments = [
        TranscriptSegment("s1", 0, 2000, "uno"),
        TranscriptSegment("s1", 1500, 3000, "dos"),
    ]
    rows = census_segments("s1", segments)
    assert rows[0]["gap_ms"] == -500.0
    assert rows[0]["bin"] == "OVERLAP"
    assert rows[0]["kind"] == "OVERLAP"
