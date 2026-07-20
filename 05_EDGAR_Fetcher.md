# Phase 1 — Start Here: SEC EDGAR Fetcher

**Status:** `[ ] Not started`  
**Why first:** Everything downstream (schema, vector store, metrics table) is shaped by what EDGAR actually returns. Inspect real data before designing infrastructure.

---

## SEC EDGAR API — Key Endpoints

```
Base URL: https://data.sec.gov/

1. Company facts (all filings for a company):
   GET /submissions/CIK{cik_padded}.json

2. Filing document list:
   GET /submissions/CIK{cik_padded}.json  → .filings.recent

3. Actual filing documents:
   https://www.sec.gov/Archives/edgar/data/{cik}/{accession_number}/

4. XBRL structured data (financial facts):
   GET /api/xbrl/companyfacts/CIK{cik_padded}.json
```

**No auth required** — SEC EDGAR is public. Just set a `User-Agent` header.

---

## Bank CIK Reference

| Bank | Ticker | CIK |
|------|--------|-----|
| JPMorgan Chase | JPM | 0000019617 |
| Bank of America | BAC | 0000070858 |
| Goldman Sachs | GS | 0000886982 |
| Morgan Stanley | MS | 0000895421 |
| Wells Fargo | WFC | 0000072971 |
| Citigroup | C | 0000831001 |

---

## Implementation

### `src/ingestion/sec_fetcher.py`

```python
import requests
import boto3
import json
import time
from pathlib import Path
from datetime import datetime

EDGAR_BASE = "https://data.sec.gov"
EDGAR_ARCHIVE = "https://www.sec.gov/Archives/edgar/data"
HEADERS = {"User-Agent": "BankPeerReview contact@yourcompany.com"}  # Required by SEC

s3 = boto3.client("s3", region_name="us-east-1")
BUCKET = "bank-peer-review-docs"


def get_recent_filings(cik: str, form_type: str = "10-Q", count: int = 8) -> list[dict]:
    """
    Fetch recent filings of a given form type for a bank.
    Returns list of filing metadata dicts.
    """
    cik_padded = cik.zfill(10)
    url = f"{EDGAR_BASE}/submissions/CIK{cik_padded}.json"
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    filings = data["filings"]["recent"]
    results = []

    for i, form in enumerate(filings["form"]):
        if form == form_type and len(results) < count:
            results.append({
                "cik": cik,
                "bank_name": data["name"],
                "ticker": data.get("tickers", [None])[0],
                "form_type": form,
                "accession_number": filings["accessionNumber"][i],
                "filing_date": filings["filingDate"][i],
                "period_of_report": filings["reportDate"][i],
                "primary_document": filings["primaryDocument"][i],
            })

    return results


def get_pdf_url(cik: str, accession_number: str, primary_doc: str) -> str:
    """Build the direct URL to the primary filing document."""
    acc_no_clean = accession_number.replace("-", "")
    return f"{EDGAR_ARCHIVE}/{cik}/{acc_no_clean}/{primary_doc}"


def download_filing_to_s3(
    cik: str,
    bank_name: str,
    ticker: str,
    form_type: str,
    period: str,
    filing_date: str,
    accession_number: str,
    primary_doc: str,
) -> str:
    """Download filing PDF/HTML and upload to S3. Returns S3 key."""
    url = get_pdf_url(cik, accession_number, primary_doc)

    time.sleep(0.1)  # SEC rate limit: 10 requests/sec
    resp = requests.get(url, headers=HEADERS, timeout=60, stream=True)
    resp.raise_for_status()

    # Parse period to fiscal year + quarter
    period_date = datetime.strptime(period, "%Y-%m-%d")
    fiscal_year = period_date.year
    quarter = f"Q{(period_date.month - 1) // 3 + 1}"

    file_ext = Path(primary_doc).suffix or ".htm"
    s3_key = f"raw/{ticker}/{fiscal_year}/{quarter}/{form_type}{file_ext}"

    s3.upload_fileobj(
        resp.raw,
        BUCKET,
        s3_key,
        ExtraArgs={
            "ContentType": "application/pdf" if file_ext == ".pdf" else "text/html",
            "Metadata": {
                "bank_name": bank_name,
                "ticker": ticker,
                "form_type": form_type,
                "fiscal_year": str(fiscal_year),
                "quarter": quarter,
                "period_end": period,
                "filing_date": filing_date,
                "accession_number": accession_number,
                "source_url": url,
            },
        },
    )

    print(f"Uploaded: s3://{BUCKET}/{s3_key}")
    return s3_key


def fetch_bank_filings(
    cik: str,
    form_types: list[str] = ("10-Q", "10-K"),
    quarters_back: int = 8,
) -> list[str]:
    """Fetch all recent filings for a bank and upload to S3."""
    s3_keys = []
    for form_type in form_types:
        count = quarters_back if form_type == "10-Q" else 3
        filings = get_recent_filings(cik, form_type=form_type, count=count)
        for filing in filings:
            s3_key = download_filing_to_s3(
                cik=filing["cik"],
                bank_name=filing["bank_name"],
                ticker=filing["ticker"],
                form_type=filing["form_type"],
                period=filing["period_of_report"],
                filing_date=filing["filing_date"],
                accession_number=filing["accession_number"],
                primary_doc=filing["primary_document"],
            )
            s3_keys.append(s3_key)

    return s3_keys


# XBRL structured data — best source for financial metrics
def get_financial_facts(cik: str, concept: str = "us-gaap/NetIncomeLoss") -> list[dict]:
    """
    Pull structured XBRL financial data for a specific accounting concept.
    More reliable than extracting from PDF text.
    """
    cik_padded = cik.zfill(10)
    url = f"{EDGAR_BASE}/api/xbrl/companyfacts/CIK{cik_padded}.json"
    resp = requests.get(url, headers=HEADERS, timeout=60)
    resp.raise_for_status()
    facts = resp.json()

    # Navigate: facts > us-gaap > {concept} > units > USD > [...]
    ns, metric = concept.split("/")
    try:
        entries = facts["facts"][ns][metric]["units"]["USD"]
        # Filter to quarterly filings (form 10-Q)
        return [e for e in entries if e.get("form") in ("10-Q", "10-K")]
    except KeyError:
        return []


if __name__ == "__main__":
    # Quick test: fetch JPMorgan last 8 quarters
    BANKS = {
        "JPM": "0000019617",
        "BAC": "0000070858",
        "GS":  "0000886982",
    }

    for ticker, cik in BANKS.items():
        print(f"\nFetching {ticker}...")
        keys = fetch_bank_filings(cik, form_types=["10-Q", "10-K"], quarters_back=4)
        print(f"  {len(keys)} filings uploaded to S3")

        # Also pull structured NI data via XBRL
        ni_data = get_financial_facts(cik, "us-gaap/NetIncomeLoss")
        print(f"  {len(ni_data)} NetIncomeLoss data points via XBRL")
```

---

## XBRL Concepts for Banking Metrics

Use XBRL facts wherever possible — more reliable than PDF extraction.

| Metric | XBRL Concept |
|--------|-------------|
| Net Income | `us-gaap/NetIncomeLoss` |
| Total Assets | `us-gaap/Assets` |
| Total Deposits | `us-gaap/Deposits` |
| Net Interest Income | `us-gaap/InterestAndDividendIncomeOperating` |
| Nonperforming Loans | `us-gaap/FinancingReceivableRecordedInvestmentNonaccrualStatus` |
| Tier 1 Capital Ratio | `us-gaap/TierOneRiskBasedCapitalRatio` (if filed) |
| EPS (basic) | `us-gaap/EarningsPerShareBasic` |

> NIM and CASA are **not in XBRL** — extract from PDF text for those.

---

## S3 Bucket Structure

```
s3://bank-peer-review-docs/
├── raw/
│   ├── JPM/
│   │   ├── 2024/Q3/10-Q.htm
│   │   ├── 2024/Q2/10-Q.htm
│   │   └── 2023/annual/10-K.htm
│   ├── BAC/
│   │   └── ...
│   └── GS/
│       └── ...
└── processed/
    ├── JPM/2024/Q3/chunks.json
    └── JPM/2024/Q3/metrics.json
```

---

## Run It

```bash
# Install dependencies
pip install requests boto3

# Set AWS credentials (use IAM role in prod, not static keys)
export AWS_PROFILE=your-profile
export AWS_DEFAULT_REGION=us-east-1

# Run fetcher
python src/ingestion/sec_fetcher.py
```

---

## What to Inspect After First Run

After fetching your first few filings, answer these before moving to Phase 1.4 (chunking):

1. **Format:** Are documents HTML or PDF? (Most 10-Q/10-K are HTML on EDGAR — easier to parse than PDF)
2. **Table structure:** Are NIM/CASA tables machine-readable or image-scanned?
3. **Section consistency:** Do all banks use the same section headers? (Affects clause chunker)
4. **XBRL coverage:** Which metrics are available in XBRL vs PDF-only?

---

**Next:** [Phase 1.4 — Document Loader & Chunker] ← (file to be created after EDGAR inspection)  
**Back to phases:** [PROJECT_PHASES.md](PROJECT_PHASES.md)
