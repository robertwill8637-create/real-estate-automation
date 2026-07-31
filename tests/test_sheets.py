import csv
from datetime import date
from pathlib import Path

from src.models import Lead, LeadType
from src.sheets import CsvSheetWriter, run_log_summary


def make_lead(case="PB-2026-1101", parcel="P1") -> Lead:
    return Lead(
        date_found=date(2026, 7, 31),
        county="oklahoma",
        lead_type=LeadType.PROBATE,
        case_number=case,
        case_filed_date=date(2026, 7, 29),
        case_url="https://www.oscn.net/dockets/GetCaseInformation.aspx?db=oklahoma&number=" + case,
        subject_name="MARGARET ANN WILLIAMSON",
        parcel_id=parcel,
        property_address="123 NW 10TH ST OKLAHOMA CITY OK",
        owner_mailing_address="PO BOX 9 EDMOND OK",
        absentee_flag=True,
        assessed_value=185000,
        match_confidence=0.91,
    )


def read_csv(path: Path) -> list[list[str]]:
    with path.open() as fh:
        return list(csv.reader(fh))


def test_append_writes_header_once_and_appends(tmp_path):
    w = CsvSheetWriter(tmp_path)
    w.append_leads("PROBATE", [make_lead()])
    w.append_leads("PROBATE", [make_lead(case="PB-2026-1102", parcel="P2")])
    rows = read_csv(tmp_path / "PROBATE.csv")
    assert rows[0] == Lead.SHEET_COLUMNS
    assert len(rows) == 3  # header + 2 appended rows, nothing overwritten


def test_status_and_notes_written_blank(tmp_path):
    w = CsvSheetWriter(tmp_path)
    w.append_leads("PROBATE", [make_lead()])
    rows = read_csv(tmp_path / "PROBATE.csv")
    header, row = rows[0], rows[1]
    assert row[header.index("status")] == ""
    assert row[header.index("notes")] == ""


def test_absentee_and_confidence_formatting(tmp_path):
    w = CsvSheetWriter(tmp_path)
    lead = make_lead()
    lead.match_confidence = 0.62
    lead.needs_review = True
    w.append_leads("PROBATE", [lead])
    rows = read_csv(tmp_path / "PROBATE.csv")
    header, row = rows[0], rows[1]
    assert row[header.index("absentee_flag")] == "TRUE"
    assert row[header.index("match_confidence")] == "0.62 NEEDS REVIEW"


def test_run_log_summary_shape(tmp_path):
    from datetime import datetime, timezone

    w = CsvSheetWriter(tmp_path)
    summary = run_log_summary(
        datetime(2026, 7, 31, 12, 0, tzinfo=timezone.utc),
        {"cases_seen": 5, "new_rows": 2, "duration_seconds": 12.5},
        ["cleveland: search failed"],
    )
    w.append_run_log(summary)
    rows = read_csv(tmp_path / "RUN_LOG.csv")
    assert rows[1][rows[0].index("errors")] == "cleveland: search failed"
    assert rows[1][rows[0].index("cases_seen")] == "5"
