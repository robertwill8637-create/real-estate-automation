"""SQLite state: dedupe source of truth, run log, filter-decision log.

The sheet is a human view; this database decides what is new (spec section 7).
Primary key (county, case_number, parcel_id) — an unmatched case uses
parcel_id '' so a later successful match still produces a new row.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS seen_leads (
    county       TEXT NOT NULL,
    case_number  TEXT NOT NULL,
    parcel_id    TEXT NOT NULL DEFAULT '',
    lead_type    TEXT NOT NULL,
    first_seen   TEXT NOT NULL,
    PRIMARY KEY (county, case_number, parcel_id)
);

CREATE TABLE IF NOT EXISTS filter_decisions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at       TEXT NOT NULL,
    county       TEXT NOT NULL,
    case_number  TEXT NOT NULL,
    plaintiff    TEXT,
    is_foreclosure INTEGER NOT NULL,
    reason       TEXT
);

CREATE TABLE IF NOT EXISTS runs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at   TEXT NOT NULL,
    finished_at  TEXT,
    cases_seen   INTEGER DEFAULT 0,
    cases_filtered_out INTEGER DEFAULT 0,
    matched      INTEGER DEFAULT 0,
    unmatched    INTEGER DEFAULT 0,
    new_rows     INTEGER DEFAULT 0,
    errors       TEXT DEFAULT ''
);
"""


class Store:
    def __init__(self, path: str | Path = "leadwatcher.db"):
        self.conn = sqlite3.connect(str(path))
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def is_new(self, county: str, case_number: str, parcel_id: str = "") -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM seen_leads WHERE county=? AND case_number=? AND parcel_id=?",
            (county, case_number, parcel_id),
        ).fetchone()
        return row is None

    def case_seen(self, county: str, case_number: str) -> bool:
        """True if any (case, parcel) key for this case exists — i.e. the
        case was fully processed on a prior run and can be skipped without a
        detail fetch. Overlapping filed-date windows make this the hot path."""
        row = self.conn.execute(
            "SELECT 1 FROM seen_leads WHERE county=? AND case_number=? LIMIT 1",
            (county, case_number),
        ).fetchone()
        return row is not None

    def mark_seen(self, county: str, case_number: str, parcel_id: str, lead_type: str) -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO seen_leads (county, case_number, parcel_id, lead_type, first_seen)"
            " VALUES (?, ?, ?, ?, ?)",
            (county, case_number, parcel_id, lead_type, self._now()),
        )
        self.conn.commit()

    def log_filter_decision(self, county: str, case_number: str, plaintiff: str,
                            is_foreclosure: bool, reason: str) -> None:
        self.conn.execute(
            "INSERT INTO filter_decisions (run_at, county, case_number, plaintiff, is_foreclosure, reason)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (self._now(), county, case_number, plaintiff, int(is_foreclosure), reason),
        )
        self.conn.commit()

    def start_run(self) -> int:
        cur = self.conn.execute("INSERT INTO runs (started_at) VALUES (?)", (self._now(),))
        self.conn.commit()
        return cur.lastrowid

    def finish_run(self, run_id: int, **counts) -> None:
        cols = ", ".join(f"{k}=?" for k in counts)
        self.conn.execute(
            f"UPDATE runs SET finished_at=?, {cols} WHERE id=?",
            (self._now(), *counts.values(), run_id),
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()
