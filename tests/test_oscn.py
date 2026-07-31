"""Parser tests against fixtures/synthetic/. When Phase 0 lands real
captures in fixtures/phase0/, point these at the real files and fix whatever
breaks — that divergence is exactly what the tests are for."""
from datetime import date

from src.sources.oscn import OSCNClient

from .conftest import load_fixture

parser = OSCNClient(client=None)  # parsing only; no network


class TestSearchResults:
    def test_pb_results(self):
        stubs = parser.parse_search_results(
            load_fixture("oscn-pb-results.html"), county="oklahoma", case_type="PB"
        )
        assert [s.case_number for s in stubs] == ["PB-2026-1101", "PB-2026-1102"]
        first = stubs[0]
        assert first.filed_date == date(2026, 7, 29)
        assert "ESTATE OF MARGARET ANN WILLIAMSON" in first.style
        assert "GetCaseInformation.aspx" in first.detail_url
        assert first.detail_url.startswith("https://www.oscn.net/dockets/")

    def test_cj_results(self):
        stubs = parser.parse_search_results(
            load_fixture("oscn-cj-results.html"), county="oklahoma", case_type="CJ"
        )
        assert [s.case_number for s in stubs] == ["CJ-2026-4501", "CJ-2026-4502"]
        assert "MIDFIRST BANK" in stubs[0].style

    def test_empty_page_yields_nothing(self):
        assert parser.parse_search_results("<html><body>No records</body></html>", "oklahoma", "PB") == []


class TestCaseDetail:
    def test_probate_detail(self):
        d = parser.parse_case_detail(load_fixture("oscn-pb-case.html"), "oklahoma", "PB-2026-1101")
        assert d.filed_date == date(2026, 7, 29)
        roles = {p.role for p in d.parties}
        assert "Decedent" in roles and "Petitioner" in roles
        decedent = next(p for p in d.parties if p.role == "Decedent")
        assert decedent.name == "WILLIAMSON, MARGARET ANN"
        assert "IN THE MATTER OF" in d.style.upper()

    def test_foreclosure_detail(self):
        d = parser.parse_case_detail(load_fixture("oscn-cj-case-foreclosure.html"), "oklahoma", "CJ-2026-4501")
        assert OSCNClient.plaintiffs(d) == ["MIDFIRST BANK"]
        assert OSCNClient.defendants(d) == ["PRUETT, HARLAN J", "PRUETT, DANA M"]
        assert "FORECLOSE" in d.docket_text.upper()

    def test_debt_case_docket_lacks_foreclosure_terms(self):
        d = parser.parse_case_detail(load_fixture("oscn-cj-case-debt.html"), "oklahoma", "CJ-2026-4502")
        assert "FORECLOS" not in d.docket_text.upper()
        assert OSCNClient.plaintiffs(d) == ["ACME COLLECTIONS LLC"]
