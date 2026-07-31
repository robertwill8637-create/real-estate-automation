"""Pydantic models shared across the pipeline."""
from __future__ import annotations

from datetime import date
from enum import Enum
from typing import ClassVar, Optional

from pydantic import BaseModel, Field


class LeadType(str, Enum):
    PROBATE = "PROBATE"
    FORECLOSURE = "FORECLOSURE"


class CaseStub(BaseModel):
    """One row from an OSCN docket search results page."""

    county: str
    case_number: str
    case_type: str  # PB | CJ
    style: str  # full case caption as shown in results
    filed_date: Optional[date] = None
    detail_url: str


class Party(BaseModel):
    name: str
    role: str  # e.g. Plaintiff, Defendant, Petitioner, Decedent


class CaseDetail(BaseModel):
    county: str
    case_number: str
    style: str
    filed_date: Optional[date] = None
    parties: list[Party] = Field(default_factory=list)
    docket_text: str = ""  # concatenated early docket entries, for filtering
    detail_url: str = ""


class Parcel(BaseModel):
    """One parcel record from a county assessor."""

    county: str
    parcel_id: str
    owner_name: str
    property_address: str = ""
    owner_mailing_address: str = ""
    assessed_value: Optional[int] = None
    year_built: Optional[int] = None


class Lead(BaseModel):
    """One output row. Maps 1:1 to the sheet schema in the spec (section 7).

    One row per (case, parcel). A case with no parcel match still becomes a
    row with empty parcel fields and a NEEDS REVIEW flag: never silently drop.
    """

    date_found: date
    county: str
    lead_type: LeadType
    case_number: str
    case_filed_date: Optional[date] = None
    case_url: str = ""
    subject_name: str = ""
    co_party_name: str = ""
    plaintiff: str = ""  # foreclosure only
    parcel_id: str = ""
    property_address: str = ""
    owner_mailing_address: str = ""
    absentee_flag: bool = False
    assessed_value: Optional[int] = None
    year_built: Optional[int] = None
    match_confidence: float = 0.0
    needs_review: bool = False

    SHEET_COLUMNS: ClassVar[list[str]] = [
        "date_found",
        "county",
        "lead_type",
        "case_number",
        "case_filed_date",
        "case_url",
        "subject_name",
        "co_party_name",
        "plaintiff",
        "parcel_id",
        "property_address",
        "owner_mailing_address",
        "absentee_flag",
        "assessed_value",
        "year_built",
        "match_confidence",
        "status",
        "notes",
    ]

    def to_sheet_row(self) -> list:
        """Row in sheet column order. `status`/`notes` are written blank once
        at append time and never touched again (operator-owned)."""
        confidence = f"{self.match_confidence:.2f}"
        if self.needs_review:
            confidence += " NEEDS REVIEW"
        return [
            self.date_found.isoformat(),
            self.county.title(),
            self.lead_type.value,
            self.case_number,
            self.case_filed_date.isoformat() if self.case_filed_date else "",
            self.case_url,
            self.subject_name,
            self.co_party_name,
            self.plaintiff,
            self.parcel_id,
            self.property_address,
            self.owner_mailing_address,
            "TRUE" if self.absentee_flag else "FALSE",
            self.assessed_value if self.assessed_value is not None else "",
            self.year_built if self.year_built is not None else "",
            confidence,
            "",  # status — operator-owned
            "",  # notes — operator-owned
        ]
