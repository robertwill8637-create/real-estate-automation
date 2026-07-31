from src.store import Store


def make_store(tmp_path):
    return Store(tmp_path / "test.db")


def test_new_then_seen(tmp_path):
    s = make_store(tmp_path)
    assert s.is_new("oklahoma", "PB-2026-1101", "P123")
    s.mark_seen("oklahoma", "PB-2026-1101", "P123", "PROBATE")
    assert not s.is_new("oklahoma", "PB-2026-1101", "P123")


def test_same_case_different_parcel_is_new(tmp_path):
    s = make_store(tmp_path)
    s.mark_seen("oklahoma", "PB-2026-1101", "P123", "PROBATE")
    assert s.is_new("oklahoma", "PB-2026-1101", "P456")


def test_same_case_different_county_is_new(tmp_path):
    s = make_store(tmp_path)
    s.mark_seen("oklahoma", "PB-2026-1101", "P123", "PROBATE")
    assert s.is_new("cleveland", "PB-2026-1101", "P123")


def test_case_seen_any_parcel(tmp_path):
    s = make_store(tmp_path)
    assert not s.case_seen("oklahoma", "CJ-2026-4501")
    s.mark_seen("oklahoma", "CJ-2026-4501", "P789", "FORECLOSURE")
    assert s.case_seen("oklahoma", "CJ-2026-4501")


def test_unmatched_case_uses_empty_parcel_key(tmp_path):
    s = make_store(tmp_path)
    s.mark_seen("oklahoma", "PB-2026-1102", "", "PROBATE")
    assert not s.is_new("oklahoma", "PB-2026-1102", "")
    assert s.case_seen("oklahoma", "PB-2026-1102")


def test_run_log_roundtrip(tmp_path):
    s = make_store(tmp_path)
    run_id = s.start_run()
    s.finish_run(run_id, cases_seen=10, new_rows=3, errors="")
    row = s.conn.execute("SELECT cases_seen, new_rows, finished_at FROM runs WHERE id=?", (run_id,)).fetchone()
    assert row[0] == 10 and row[1] == 3 and row[2] is not None


def test_filter_decision_logged(tmp_path):
    s = make_store(tmp_path)
    s.log_filter_decision("oklahoma", "CJ-2026-1", "ACME LLC", False, "no lender keyword")
    row = s.conn.execute("SELECT is_foreclosure, reason FROM filter_decisions").fetchone()
    assert row[0] == 0 and "keyword" in row[1]
