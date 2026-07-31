from src import filters

KEYWORDS = filters.load_lender_keywords("config/lender_keywords.txt")


def test_keywords_load_uppercase_no_comments():
    assert "BANK" in KEYWORDS
    assert all(not k.startswith("#") for k in KEYWORDS)


def test_lender_plaintiff_admits():
    d = filters.classify_cj_case("CJ-2026-1", "MIDFIRST BANK", "PETITION", KEYWORDS)
    assert d.is_foreclosure
    assert d.plaintiff_hit is not None


def test_docket_text_alone_admits():
    # Sparse plaintiff, but the docket says foreclosure: must not be dropped.
    d = filters.classify_cj_case("CJ-2026-2", "SMITH FAMILY LP", "PETITION TO FORECLOSE MORTGAGE", KEYWORDS)
    assert d.is_foreclosure
    assert "FORECLOSE" in " ".join(d.docket_hits)


def test_debt_collection_rejected():
    d = filters.classify_cj_case("CJ-2026-3", "ACME COLLECTIONS LLC", "PETITION - INDEBTEDNESS ON CREDIT ACCOUNT", KEYWORDS)
    assert not d.is_foreclosure
    assert "no lender keyword" in d.reason


def test_decision_carries_reason_for_logging():
    d = filters.classify_cj_case("CJ-2026-4", "MIDFIRST BANK", "PETITION TO FORECLOSE MORTGAGE", KEYWORDS)
    assert "MIDFIRST" in d.reason or "BANK" in d.reason
    assert d.docket_hits
