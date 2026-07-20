"""
Inspect the structure of a real JPMorgan 10-Q HTML filing.
Fetches the real URL from EDGAR API — no guessing.
"""
import re
import warnings
import requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

HEADERS = {"User-Agent": "BankPeerReview contact@yourcompany.com"}
EDGAR_BASE = "https://data.sec.gov"
EDGAR_ARCHIVE = "https://www.sec.gov/Archives/edgar/data"

# Step 1: Get real accession number from API
print("Fetching filing list from EDGAR...")
resp = requests.get(f"{EDGAR_BASE}/submissions/CIK0000019617.json", headers=HEADERS, timeout=30)
resp.raise_for_status()
data = resp.json()

filings = data["filings"]["recent"]
# Find most recent 10-Q
idx = next(i for i, f in enumerate(filings["form"]) if f == "10-Q")
accession = filings["accessionNumber"][idx]
period    = filings["reportDate"][idx]
primary   = filings["primaryDocument"][idx]
acc_clean = accession.replace("-", "")
cik       = "19617"

url = f"{EDGAR_ARCHIVE}/{cik}/{acc_clean}/{primary}"
print(f"Period  : {period}")
print(f"Document: {primary}")
print(f"URL     : {url}")

# Step 2: Fetch and parse
print("\nFetching filing HTML...")
resp = requests.get(url, headers=HEADERS, timeout=60)
print(f"Status  : {resp.status_code}  |  Content-Type: {resp.headers.get('Content-Type','')}")
print(f"Size    : {len(resp.content):,} bytes ({len(resp.content)//1024}KB)")

soup = BeautifulSoup(resp.content, "lxml")
raw_text = soup.get_text(separator=" ", strip=True)

print(f"\nParsed text length : {len(raw_text):,} chars ({len(raw_text)//1000}K)")
print(f"Total tags         : {len(soup.find_all(True)):,}")
print(f"Tables             : {len(soup.find_all('table')):,}")
print(f"Paragraphs         : {len(soup.find_all('p')):,}")
print(f"Divs               : {len(soup.find_all('div')):,}")

# Step 3: Find Item section headers
print("\n=== Item Section Headers ===")
seen = set()
for tag in soup.find_all(True):
    text = tag.get_text(strip=True)
    if re.match(r"^(ITEM|Item)\s+\d+", text) and text not in seen and len(text) < 150:
        seen.add(text)
        print(" ", text[:120])

# Step 4: Sample first 600 chars of text to see quality
print("\n=== First 600 chars of extracted text ===")
print(raw_text[:600])

# Step 5: Check if NIM / NPA appear in the text
print("\n=== Key term presence ===")
lower = raw_text.lower()
for term in ["net interest margin", "nim", "nonperforming", "npa", "tier 1", "tier-1",
             "return on equity", "return on assets", "net interest income"]:
    count = lower.count(term)
    print(f"  '{term}': {count} occurrences")
