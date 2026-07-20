"""
EDGAR inspection script — run this to understand what data is available
before committing to a schema or ingestion strategy.
"""
from src.ingestion.sec_fetcher import get_recent_filings, get_all_xbrl_facts
import requests, time

HEADERS = {"User-Agent": "BankPeerReview contact@yourcompany.com"}
EDGAR_BASE = "https://data.sec.gov"

# ── 1. Filing format check ────────────────────────────────────────────────────
print("=== JPMorgan Recent Filings ===")
filings = get_recent_filings("0000019617", form_type="10-Q", count=4)
for f in filings:
    print(" ", f["period_of_report"], "|", f["form_type"], "|", f["filing_date"], "|", f["primary_document"])

# ── 2. XBRL structured facts ──────────────────────────────────────────────────
print()
print("=== JPMorgan XBRL Structured Facts ===")
facts = get_all_xbrl_facts("0000019617")
for concept, rows in facts.items():
    recent = sorted(rows, key=lambda x: x["period_end"], reverse=True)[:1]
    if recent:
        r = recent[0]
        val = r["value"]
        display = "${:.2f}B".format(val / 1e9) if val and abs(val) > 1_000_000 else str(val)
        print("  {:<30} {:>3} pts  latest: {} = {}".format(concept, len(rows), r["period_end"], display))
    else:
        print("  {:<30}   0 pts  NOT AVAILABLE via XBRL".format(concept))

# ── 3. Search for better XBRL concept names for missing metrics ───────────────
print()
print("=== Searching for alternative XBRL concepts ===")
time.sleep(0.2)
url = "{}/api/xbrl/companyfacts/CIK0000019617.json".format(EDGAR_BASE)
resp = requests.get(url, headers=HEADERS, timeout=60)
facts_raw = resp.json()
gaap = facts_raw["facts"].get("us-gaap", {})

# Search for concepts related to what we're missing
search_terms = ["NetInterest", "EarningsPerShare", "Tier", "Capital", "Nonperform", "Nonaccrual", "NIM"]
print("\nConcepts available in us-gaap that match our missing metrics:")
for term in search_terms:
    matches = [k for k in gaap.keys() if term.lower() in k.lower()]
    if matches:
        for m in matches[:3]:
            units = list(gaap[m].get("units", {}).keys())
            count = sum(len(v) for v in gaap[m]["units"].values())
            print("  {:60s}  ({} pts, units: {})".format(m, count, units))
