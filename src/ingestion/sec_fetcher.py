"""
SEC EDGAR fetcher.
Downloads 10-Q / 10-K filings for a list of banks and uploads them to S3.
Also pulls structured XBRL financial facts (no PDF parsing needed for those metrics).
"""

import time
from datetime import datetime
from pathlib import Path

import boto3
import requests

from src.bank_registry import CIK_BY_TICKER
from src.config import settings

# ── Constants ────────────────────────────────────────────────────────────────

EDGAR_BASE = "https://data.sec.gov"
EDGAR_ARCHIVE = "https://www.sec.gov/Archives/edgar/data"
HEADERS = {"User-Agent": settings.edgar_user_agent}

# Global banks in scope — add more as needed
BANKS: dict[str, str] = CIK_BY_TICKER

# XBRL concepts confirmed available via SEC EDGAR for major US banks.
# Verified against JPMorgan (CIK 0000019617) — inspect_edgar.py shows actual data points.
#
# NOT available in XBRL (need HTML extraction in metric_extractor.py):
#   - NIM (Net Interest Margin) — not a GAAP concept, computed ratio
#   - NPA / Nonperforming loans — not filed in standard XBRL by large banks
#   - EPS basic — JPM does not file EarningsPerShareBasic in XBRL
#   - Tier-1 ratio — only dollar amount available, not the ratio
XBRL_CONCEPTS: dict[str, str] = {
    "net_income":        "us-gaap/NetIncomeLoss",          # 221 pts for JPM
    "total_assets":      "us-gaap/Assets",                 # 194 pts for JPM
    "total_deposits":    "us-gaap/Deposits",               # 136 pts for JPM
    "tier1_capital_usd": "us-gaap/TierOneRiskBasedCapital", # 24 pts — dollar amount, not ratio
}

# ── S3 client ────────────────────────────────────────────────────────────────

s3 = boto3.client("s3", region_name=settings.aws_region)


# ── Filing metadata ───────────────────────────────────────────────────────────

def get_recent_filings(
    cik: str,
    form_type: str = "10-Q",
    count: int = 8,
) -> list[dict]:
    """Return metadata for the most recent `count` filings of `form_type`."""
    cik_padded = cik.zfill(10)
    url = f"{EDGAR_BASE}/submissions/CIK{cik_padded}.json"

    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    filings = data["filings"]["recent"]
    results: list[dict] = []

    for i, form in enumerate(filings["form"]):
        if form == form_type and len(results) < count:
            results.append({
                "cik": cik,
                "bank_name": data["name"],
                "ticker": (data.get("tickers") or [None])[0],
                "form_type": form,
                "accession_number": filings["accessionNumber"][i],
                "filing_date": filings["filingDate"][i],
                "period_of_report": filings["reportDate"][i],
                "primary_document": filings["primaryDocument"][i],
            })

    return results


# ── S3 key helpers ────────────────────────────────────────────────────────────

def _period_to_quarter(period: str) -> tuple[int, str]:
    """'2024-09-30' → (2024, 'Q3')"""
    dt = datetime.strptime(period, "%Y-%m-%d")
    quarter = f"Q{(dt.month - 1) // 3 + 1}"
    return dt.year, quarter


def _s3_key(ticker: str, fiscal_year: int, quarter: str, form_type: str, ext: str) -> str:
    if form_type == "10-K":
        return f"raw/{ticker}/{fiscal_year}/annual/{form_type}{ext}"
    return f"raw/{ticker}/{fiscal_year}/{quarter}/{form_type}{ext}"


# ── Download + upload ─────────────────────────────────────────────────────────

def download_filing_to_s3(filing: dict) -> str | None:
    """
    Downloads the primary filing document and uploads it to S3.
    Returns the S3 key on success, None if already exists.
    """
    cik = filing["cik"]
    ticker = filing["ticker"] or cik
    form_type = filing["form_type"]
    period = filing["period_of_report"]
    primary_doc = filing["primary_document"]

    fiscal_year, quarter = _period_to_quarter(period)
    ext = Path(primary_doc).suffix or ".htm"
    s3_key = _s3_key(ticker, fiscal_year, quarter, form_type, ext)

    # Skip if already ingested
    try:
        s3.head_object(Bucket=settings.s3_bucket, Key=s3_key)
        print(f"  [skip] already in S3: {s3_key}")
        return s3_key
    except s3.exceptions.ClientError:
        pass

    # Build filing URL
    acc_no_clean = filing["accession_number"].replace("-", "")
    url = f"{EDGAR_ARCHIVE}/{cik}/{acc_no_clean}/{primary_doc}"

    time.sleep(0.15)  # SEC rate limit: max 10 req/sec
    resp = requests.get(url, headers=HEADERS, timeout=60, stream=True)
    if resp.status_code != 200:
        print(f"  [warn] HTTP {resp.status_code} for {url}")
        return None

    content_type = "application/pdf" if ext == ".pdf" else "text/html"

    s3.upload_fileobj(
        resp.raw,
        settings.s3_bucket,
        s3_key,
        ExtraArgs={
            "ContentType": content_type,
            "Metadata": {
                "bank_name":        filing["bank_name"],
                "ticker":           ticker,
                "form_type":        form_type,
                "fiscal_year":      str(fiscal_year),
                "quarter":          quarter,
                "period_end":       period,
                "filing_date":      filing["filing_date"],
                "accession_number": filing["accession_number"],
                "source_url":       url,
            },
        },
    )
    print(f"  [ok]   uploaded: s3://{settings.s3_bucket}/{s3_key}")
    return s3_key


# ── XBRL structured facts ─────────────────────────────────────────────────────

def get_xbrl_facts(cik: str, concept_key: str) -> list[dict]:
    """
    Pull structured XBRL data for a metric.
    concept_key is one of XBRL_CONCEPTS keys (e.g. 'net_income').
    Returns list of {value, period_end, form, fiscal_year, quarter}.
    """
    concept_path = XBRL_CONCEPTS.get(concept_key)
    if not concept_path:
        raise ValueError(f"Unknown concept: {concept_key}. Valid: {list(XBRL_CONCEPTS)}")

    cik_padded = cik.zfill(10)
    url = f"{EDGAR_BASE}/api/xbrl/companyfacts/CIK{cik_padded}.json"
    time.sleep(0.15)
    resp = requests.get(url, headers=HEADERS, timeout=60)
    resp.raise_for_status()
    facts = resp.json()

    ns, metric = concept_path.split("/")
    try:
        entries = facts["facts"][ns][metric]["units"].get("USD", []) or \
                  facts["facts"][ns][metric]["units"].get("pure", [])
    except KeyError:
        return []

    results = []
    for entry in entries:
        if entry.get("form") not in ("10-Q", "10-K"):
            continue
        period_end = entry.get("end", "")
        fiscal_year, quarter = _period_to_quarter(period_end) if period_end else (None, None)
        results.append({
            "concept":     concept_key,
            "value":       entry.get("val"),
            "period_end":  period_end,
            "form_type":   entry.get("form"),
            "fiscal_year": fiscal_year,
            "quarter":     quarter,
            "accession":   entry.get("accn"),
        })

    return results


def get_all_xbrl_facts(cik: str) -> dict[str, list[dict]]:
    """Pull all tracked XBRL metrics for a bank in one call (reuses single API fetch)."""
    cik_padded = cik.zfill(10)
    url = f"{EDGAR_BASE}/api/xbrl/companyfacts/CIK{cik_padded}.json"
    time.sleep(0.15)
    resp = requests.get(url, headers=HEADERS, timeout=60)
    resp.raise_for_status()
    facts = resp.json()

    result: dict[str, list[dict]] = {}

    for concept_key, concept_path in XBRL_CONCEPTS.items():
        ns, metric = concept_path.split("/")
        try:
            units = facts["facts"][ns][metric]["units"]
            entries = units.get("USD") or units.get("pure") or []
        except KeyError:
            result[concept_key] = []
            continue

        rows = []
        for entry in entries:
            if entry.get("form") not in ("10-Q", "10-K"):
                continue
            period_end = entry.get("end", "")
            fiscal_year, quarter = _period_to_quarter(period_end) if period_end else (None, None)
            rows.append({
                "concept":     concept_key,
                "value":       entry.get("val"),
                "period_end":  period_end,
                "form_type":   entry.get("form"),
                "fiscal_year": fiscal_year,
                "quarter":     quarter,
            })
        result[concept_key] = rows

    return result


# ── Main ingestion function ───────────────────────────────────────────────────

def ingest_bank(
    ticker: str,
    form_types: list[str] = ("10-Q", "10-K"),
    quarters_back: int = 8,
) -> dict:
    """
    Full ingestion for one bank:
    1. Downloads filings to S3
    2. Pulls XBRL structured metrics
    Returns summary dict.
    """
    cik = BANKS.get(ticker)
    if not cik:
        raise ValueError(f"Unknown ticker '{ticker}'. Known: {list(BANKS)}")

    print(f"\n{'='*60}")
    print(f"Ingesting: {ticker} (CIK: {cik})")
    print(f"{'='*60}")

    # Step 1: Download filings to S3
    s3_keys: list[str] = []
    for form_type in form_types:
        count = quarters_back if form_type == "10-Q" else 3
        print(f"\n  Fetching {count}x {form_type} filings...")
        filings = get_recent_filings(cik, form_type=form_type, count=count)
        for filing in filings:
            key = download_filing_to_s3(filing)
            if key:
                s3_keys.append(key)

    # Step 2: Pull XBRL structured metrics
    print(f"\n  Fetching XBRL structured metrics...")
    xbrl_facts = get_all_xbrl_facts(cik)
    for concept, rows in xbrl_facts.items():
        print(f"    {concept}: {len(rows)} data points")

    return {
        "ticker": ticker,
        "cik": cik,
        "s3_keys": s3_keys,
        "xbrl_facts": xbrl_facts,
    }


# ── CLI entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    tickers = sys.argv[1:] if len(sys.argv) > 1 else ["JPM", "BAC", "GS"]

    for ticker in tickers:
        result = ingest_bank(ticker, form_types=["10-Q", "10-K"], quarters_back=4)

        # Quick XBRL preview
        ni = result["xbrl_facts"].get("net_income", [])
        recent = sorted(ni, key=lambda x: x["period_end"], reverse=True)[:4]
        if recent:
            print(f"\n  Recent Net Income for {ticker}:")
            for r in recent:
                val_m = r["value"] / 1_000_000 if r["value"] else 0
                print(f"    {r['period_end']} ({r['form_type']}): ${val_m:,.0f}M")
