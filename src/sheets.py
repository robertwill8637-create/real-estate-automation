"""Append-only Google Sheets writer.

The single most important rule (spec section 7): the job never overwrites
`status` or `notes`. This writer enforces that structurally — the only write
operation it exposes is append_rows; there is no update/overwrite path at
all. Rows are appended with blank status/notes and never touched again.

With no service-account credentials configured, falls back to writing CSVs
under out/ so milestones 2-4 can be exercised before Sheets is set up.
"""
from __future__ import annotations

import csv
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from .models import Lead

log = logging.getLogger(__name__)

RUN_LOG_COLUMNS = [
    "run_at", "cases_seen", "cases_filtered_out", "matched", "unmatched",
    "new_rows", "duration_seconds", "errors",
]


class SheetWriter:
    """Interface: append_leads(tab, leads), append_run_log(summary)."""

    def append_leads(self, tab: str, leads: list[Lead]) -> int:
        raise NotImplementedError

    def append_run_log(self, summary: dict) -> None:
        raise NotImplementedError


class CsvSheetWriter(SheetWriter):
    """Local fallback: one CSV per tab under out/. Append-only, same schema."""

    def __init__(self, out_dir: str | Path = "out"):
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)

    def _append(self, name: str, header: list[str], rows: list[list]) -> None:
        path = self.out_dir / f"{name}.csv"
        new_file = not path.exists()
        with path.open("a", newline="") as fh:
            writer = csv.writer(fh)
            if new_file:
                writer.writerow(header)
            writer.writerows(rows)

    def append_leads(self, tab: str, leads: list[Lead]) -> int:
        self._append(tab, Lead.SHEET_COLUMNS, [lead.to_sheet_row() for lead in leads])
        return len(leads)

    def append_run_log(self, summary: dict) -> None:
        self._append("RUN_LOG", RUN_LOG_COLUMNS,
                     [[summary.get(c, "") for c in RUN_LOG_COLUMNS]])


class GoogleSheetWriter(SheetWriter):
    def __init__(self, spreadsheet_key: str, service_account_file: str):
        import gspread  # imported lazily so CSV mode needs no credentials

        client = gspread.service_account(filename=service_account_file)
        self.spreadsheet = client.open_by_key(spreadsheet_key)

    def _worksheet(self, tab: str, header: list[str]):
        import gspread

        try:
            ws = self.spreadsheet.worksheet(tab)
        except gspread.WorksheetNotFound:
            ws = self.spreadsheet.add_worksheet(title=tab, rows=1, cols=len(header))
            ws.append_row(header, value_input_option="RAW")
        return ws

    def append_leads(self, tab: str, leads: list[Lead]) -> int:
        if not leads:
            return 0
        ws = self._worksheet(tab, Lead.SHEET_COLUMNS)
        # append_rows adds after the last non-empty row; it cannot clobber
        # existing cells, which is exactly the guarantee we need.
        ws.append_rows([lead.to_sheet_row() for lead in leads], value_input_option="RAW")
        return len(leads)

    def append_run_log(self, summary: dict) -> None:
        ws = self._worksheet("RUN_LOG", RUN_LOG_COLUMNS)
        ws.append_row([str(summary.get(c, "")) for c in RUN_LOG_COLUMNS],
                      value_input_option="RAW")


def make_writer() -> SheetWriter:
    """GoogleSheetWriter when GOOGLE_SHEET_KEY + GOOGLE_SERVICE_ACCOUNT_FILE
    are set; CSV fallback otherwise."""
    key = os.environ.get("GOOGLE_SHEET_KEY")
    sa_file = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE")
    if key and sa_file:
        log.info("using Google Sheets writer (spreadsheet %s)", key)
        return GoogleSheetWriter(key, sa_file)
    log.warning("GOOGLE_SHEET_KEY / GOOGLE_SERVICE_ACCOUNT_FILE not set; writing CSVs to out/")
    return CsvSheetWriter()


def run_log_summary(started_at: datetime, counts: dict, errors: list[str]) -> dict:
    return {
        "run_at": started_at.astimezone(timezone.utc).isoformat(),
        "cases_seen": counts.get("cases_seen", 0),
        "cases_filtered_out": counts.get("cases_filtered_out", 0),
        "matched": counts.get("matched", 0),
        "unmatched": counts.get("unmatched", 0),
        "new_rows": counts.get("new_rows", 0),
        "duration_seconds": counts.get("duration_seconds", 0),
        "errors": "; ".join(errors),
    }
