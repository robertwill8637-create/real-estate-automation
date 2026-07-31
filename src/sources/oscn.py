"""OSCN docket client: search results + case detail parsing.

VERIFICATION STATUS: the URL structure and parameter names here follow the
spec's section 4.1 hypothesis and are NOT yet confirmed against the live
site (Phase 0 pending — see docs/SOURCES.md). The parsers are deliberately
structure-tolerant: they key on links to GetCaseInformation.aspx and on
recognizable case-number / date shapes rather than on exact table classes,
so they survive cosmetic markup differences. They are tested against
fixtures/ which currently contain SYNTHETIC samples; replace those with
real captures from scripts/verify_sources.py before trusting output.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime
from urllib.parse import parse_qs, urljoin, urlparse

from selectolax.parser import HTMLParser

from ..models import CaseDetail, CaseStub, Party
from ..net import PoliteClient

log = logging.getLogger(__name__)

CASE_NUMBER_RE = re.compile(r"\b(?:PB|CJ|CS|SC|FD|CV)-\d{4}-\d+\b", re.I)
DATE_RE = re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b")

# Party roles as OSCN labels them on case detail pages.
PLAINTIFF_ROLES = {"PLAINTIFF", "PETITIONER"}
DEFENDANT_ROLES = {"DEFENDANT", "RESPONDENT"}


def _parse_date(text: str) -> date | None:
    m = DATE_RE.search(text)
    if not m:
        return None
    mm, dd, yyyy = m.groups()
    try:
        return datetime.strptime(f"{mm}/{dd}/{yyyy}", "%m/%d/%Y").date()
    except ValueError:
        return None


class OSCNClient:
    def __init__(self, client: PoliteClient, base_url: str = "https://www.oscn.net",
                 search_path: str = "/dockets/Results.aspx",
                 detail_path: str = "/dockets/GetCaseInformation.aspx"):
        self.client = client
        self.base_url = base_url.rstrip("/")
        self.search_path = search_path
        self.detail_path = detail_path

    # -- search -------------------------------------------------------------
    def search(self, db: str, case_type: str, filed_from: date, filed_to: date) -> list[CaseStub]:
        params = {
            "db": db,
            "dcct": case_type,
            "FiledDateL": filed_from.strftime("%m/%d/%Y"),
            "FiledDateH": filed_to.strftime("%m/%d/%Y"),
        }
        html = self.client.get(self.base_url + self.search_path, params=params)
        return self.parse_search_results(html, county=db, case_type=case_type)

    def parse_search_results(self, html: str, county: str, case_type: str) -> list[CaseStub]:
        """Extract case stubs. Strategy: every link whose href points at the
        case-detail endpoint is one result; case number comes from the link
        text or href, filed date and style from the same table row."""
        tree = HTMLParser(html)
        stubs: list[CaseStub] = []
        seen: set[str] = set()

        for a in tree.css("a"):
            href = a.attributes.get("href") or ""
            if "getcaseinformation" not in href.lower():
                continue
            case_number = self._case_number_from(a.text() or "", href)
            if not case_number or case_number in seen:
                continue
            seen.add(case_number)

            row = a
            while row is not None and row.tag != "tr":
                row = row.parent
            filed = None
            style = ""
            if row is not None:
                cells = [c.text(strip=True) for c in row.css("td")]
                for cell in cells:
                    if filed is None:
                        filed = _parse_date(cell)
                # Style: the longest cell that isn't the case number or a date.
                candidates = [c for c in cells
                              if case_number.upper() not in c.upper() and not DATE_RE.fullmatch(c)]
                if candidates:
                    style = max(candidates, key=len)

            stubs.append(CaseStub(
                county=county,
                case_number=case_number.upper(),
                case_type=case_type,
                style=style,
                filed_date=filed,
                detail_url=urljoin(self.base_url + "/dockets/", href),
            ))
        return stubs

    @staticmethod
    def _case_number_from(text: str, href: str) -> str | None:
        m = CASE_NUMBER_RE.search(text)
        if m:
            return m.group(0)
        qs = parse_qs(urlparse(href).query)
        for key in ("number", "casenumber", "cn"):
            if key in qs:
                m = CASE_NUMBER_RE.search(qs[key][0])
                if m:
                    return m.group(0)
        return None

    # -- case detail --------------------------------------------------------
    def get_case_detail(self, db: str, case_number: str, style_hint: str = "") -> CaseDetail:
        url = f"{self.base_url}{self.detail_path}?db={db}&number={case_number}"
        html = self.client.get(url)
        detail = self.parse_case_detail(html, county=db, case_number=case_number)
        detail.detail_url = url
        if not detail.style:
            detail.style = style_hint
        return detail

    def parse_case_detail(self, html: str, county: str, case_number: str) -> CaseDetail:
        """Parse parties and early docket text from a case page.

        Parties: OSCN lists them under a 'Party' / 'Parties' heading as
        'NAME, Role' lines. We scan text nodes for ', <known role>' endings,
        which survives markup changes.
        Docket text: all text after a 'Docket' heading, capped, uppercased.
        """
        tree = HTMLParser(html)
        text = tree.body.text(separator="\n") if tree.body else html

        parties: list[Party] = []
        role_line = re.compile(
            r"^(?P<name>[^,\n].{1,120}?),\s*(?P<role>Plaintiff|Petitioner|Defendant|"
            r"Respondent|Decedent|Deceased)\.?\s*$",
            re.I,
        )
        for line in (ln.strip() for ln in text.splitlines()):
            m = role_line.match(line)
            if m:
                parties.append(Party(name=m.group("name").strip(), role=m.group("role").title()))

        filed = None
        style = ""
        for line in (ln.strip() for ln in text.splitlines()):
            if filed is None and "FILED" in line.upper():
                filed = _parse_date(line)
            if not style and ("IN THE MATTER OF" in line.upper() or " V. " in line.upper()
                              or " VS. " in line.upper() or " VS " in line.upper()):
                style = line

        docket_text = ""
        docket_idx = text.upper().find("DOCKET")
        if docket_idx != -1:
            docket_text = text[docket_idx: docket_idx + 4000]

        return CaseDetail(
            county=county,
            case_number=case_number.upper(),
            style=style,
            filed_date=filed,
            parties=parties,
            docket_text=docket_text,
        )

    # -- convenience --------------------------------------------------------
    @staticmethod
    def plaintiffs(detail: CaseDetail) -> list[str]:
        return [p.name for p in detail.parties if p.role.upper() in PLAINTIFF_ROLES]

    @staticmethod
    def defendants(detail: CaseDetail) -> list[str]:
        return [p.name for p in detail.parties if p.role.upper() in DEFENDANT_ROLES]
