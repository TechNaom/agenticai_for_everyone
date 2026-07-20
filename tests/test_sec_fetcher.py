"""
Tests for SEC EDGAR fetcher.
Run: pytest tests/test_sec_fetcher.py -v

Note: These tests hit the real EDGAR API (no auth required, public data).
They make real HTTP calls — keep them out of CI unless you have network access.
Mark with @pytest.mark.integration to run selectively.
"""

import pytest
from src.ingestion.sec_fetcher import (
    BANKS,
    _period_to_quarter,
    _s3_key,
    get_recent_filings,
    get_all_xbrl_facts,
)


# ── Unit tests (no network) ───────────────────────────────────────────────────

class TestPeriodToQuarter:
    def test_q1(self):
        assert _period_to_quarter("2024-03-31") == (2024, "Q1")

    def test_q2(self):
        assert _period_to_quarter("2024-06-30") == (2024, "Q2")

    def test_q3(self):
        assert _period_to_quarter("2024-09-30") == (2024, "Q3")

    def test_q4(self):
        assert _period_to_quarter("2024-12-31") == (2024, "Q4")

    def test_year_boundary(self):
        year, q = _period_to_quarter("2023-12-31")
        assert year == 2023 and q == "Q4"


class TestS3Key:
    def test_10q_key(self):
        key = _s3_key("JPM", 2024, "Q3", "10-Q", ".htm")
        assert key == "raw/JPM/2024/Q3/10-Q.htm"

    def test_10k_key_uses_annual(self):
        key = _s3_key("JPM", 2023, "Q4", "10-K", ".htm")
        assert "annual" in key

    def test_ticker_in_key(self):
        key = _s3_key("BAC", 2024, "Q1", "10-Q", ".pdf")
        assert key.startswith("raw/BAC/")


class TestBankRegistry:
    def test_all_known_banks_have_cik(self):
        for ticker, cik in BANKS.items():
            assert cik.isdigit(), f"{ticker} CIK should be digits only"
            assert len(cik) == 10, f"{ticker} CIK should be 10 digits (zero-padded)"


# ── Integration tests (real EDGAR API) ───────────────────────────────────────

@pytest.mark.integration
class TestEdgarAPI:
    def test_get_recent_10q_filings_jpm(self):
        filings = get_recent_filings("0000019617", form_type="10-Q", count=4)
        assert len(filings) == 4
        for f in filings:
            assert f["form_type"] == "10-Q"
            assert f["ticker"] == "JPM"
            assert f["period_of_report"]  # not empty

    def test_get_recent_10k_filings_bac(self):
        filings = get_recent_filings("0000070858", form_type="10-K", count=2)
        assert len(filings) == 2
        for f in filings:
            assert f["form_type"] == "10-K"

    def test_xbrl_net_income_has_data(self):
        facts = get_all_xbrl_facts("0000019617")  # JPM
        ni = facts.get("net_income", [])
        assert len(ni) > 0, "JPMorgan should have net income XBRL data"
        row = ni[0]
        assert "value" in row
        assert "period_end" in row
        assert "fiscal_year" in row

    def test_xbrl_quarterly_filter(self):
        facts = get_all_xbrl_facts("0000019617")
        for concept, rows in facts.items():
            for row in rows:
                assert row["form_type"] in ("10-Q", "10-K"), \
                    f"Only quarterly/annual filings expected, got: {row['form_type']}"

    def test_filing_has_primary_document(self):
        filings = get_recent_filings("0000019617", form_type="10-Q", count=1)
        assert filings[0]["primary_document"]
