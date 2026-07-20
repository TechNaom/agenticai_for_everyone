"""
Download SEC EDGAR filings to local data/raw/ folder for development.
In production, sec_fetcher.py uploads to S3 instead.

Run: python download_filings.py
"""
import time
import requests
from pathlib import Path

HEADERS = {"User-Agent": "BankPeerReview contact@yourcompany.com"}
EDGAR_BASE    = "https://data.sec.gov"
EDGAR_ARCHIVE = "https://www.sec.gov/Archives/edgar/data"

DATA_DIR = Path("data/raw")

BANKS = {
    "JPM": ("JPMorgan Chase",    "0000019617"),
    "BAC": ("Bank of America",   "0000070858"),
    "GS":  ("Goldman Sachs",     "0000886982"),
    "MS":  ("Morgan Stanley",    "0000895421"),
    "WFC": ("Wells Fargo",       "0000072971"),
    "C":   ("Citigroup",         "0000831001"),
}


def get_filings(cik: str, form_type: str, count: int) -> list[dict]:
    url  = f"{EDGAR_BASE}/submissions/CIK{cik.zfill(10)}.json"
    data = requests.get(url, headers=HEADERS, timeout=30).json()
    recent = data["filings"]["recent"]
    results = []
    for i, form in enumerate(recent["form"]):
        if form == form_type and len(results) < count:
            results.append({
                "period":      recent["reportDate"][i],
                "filing_date": recent["filingDate"][i],
                "accession":   recent["accessionNumber"][i],
                "primary_doc": recent["primaryDocument"][i],
            })
    return results


def download(ticker: str, cik: str, form_type: str, count: int = 4) -> list[Path]:
    saved = []
    filings = get_filings(cik, form_type, count)

    for f in filings:
        period    = f["period"]          # e.g. "2026-03-31"
        year      = period[:4]
        month     = int(period[5:7])
        quarter   = f"Q{(month - 1) // 3 + 1}"
        folder    = DATA_DIR / ticker / year / (quarter if form_type == "10-Q" else "annual")
        folder.mkdir(parents=True, exist_ok=True)

        ext      = Path(f["primary_doc"]).suffix or ".htm"
        out_path = folder / f"{form_type}{ext}"

        if out_path.exists():
            print(f"  [skip] {out_path} already exists")
            saved.append(out_path)
            continue

        acc_clean = f["accession"].replace("-", "")
        url = f"{EDGAR_ARCHIVE}/{cik.lstrip('0')}/{acc_clean}/{f['primary_doc']}"

        time.sleep(0.15)   # SEC rate limit
        resp = requests.get(url, headers=HEADERS, timeout=60, stream=True)
        if resp.status_code != 200:
            print(f"  [warn] HTTP {resp.status_code}  {url}")
            continue

        with open(out_path, "wb") as fh:
            for chunk in resp.iter_content(chunk_size=65536):
                fh.write(chunk)

        size_kb = out_path.stat().st_size // 1024
        print(f"  [ok]  {out_path}  ({size_kb} KB)  period={period}")
        saved.append(out_path)

    return saved


if __name__ == "__main__":
    import sys

    # Default: 3 banks, last 4 quarters 10-Q + last 2 annual 10-K
    tickers = sys.argv[1:] if len(sys.argv) > 1 else ["JPM", "BAC", "GS"]

    total = []
    for ticker in tickers:
        name, cik = BANKS[ticker]
        print(f"\n{'='*55}")
        print(f"  {ticker} — {name}")
        print(f"{'='*55}")

        print("  10-Q filings:")
        total += download(ticker, cik, "10-Q", count=4)

        print("  10-K filings:")
        total += download(ticker, cik, "10-K", count=2)

    print(f"\nDone. {len(total)} files saved to data/raw/")
