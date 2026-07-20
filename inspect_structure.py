"""
Find where the real PART I body starts in the iXBRL HTML.
Looks at HTML element IDs/names and text around each PART occurrence.
"""
import re, warnings, requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
HEADERS = {"User-Agent": "BankPeerReview contact@yourcompany.com"}
URL = "https://www.sec.gov/Archives/edgar/data/19617/000162828026029344/jpm-20260331.htm"

resp = requests.get(URL, headers=HEADERS, timeout=60)
soup = BeautifulSoup(resp.content, "lxml")

# 1. Any elements with ID/name containing "item" or "part"
print("=== Elements with id/name containing 'item' or 'part' ===")
for tag in soup.find_all(id=re.compile(r"(item|part)", re.I)):
    txt = tag.get_text(strip=True)[:80]
    print(f"  <{tag.name} id='{tag.get('id')}'>  text: {txt}")

# 2. Find all PART I / PART II occurrences in raw text and show 200 chars of context
text = soup.get_text(separator="\n", strip=True)
print("\n=== PART I / II occurrences (with 150 chars of context after) ===")
for m in re.finditer(r"\bPART\s+I{1,3}\b", text):
    snippet = text[m.start(): m.start()+200].replace("\n", " ")
    print(f"\n  [{m.start():>8}] {snippet}")

# 3. Show what comes immediately after "CONSOLIDATED" (start of real financial statements)
print("\n=== 'CONSOLIDATED' occurrences ===")
for m in re.finditer(r"CONSOLIDATED\b", text):
    snippet = text[m.start(): m.start()+120].replace("\n", " ")
    print(f"  [{m.start():>8}] {snippet}")
    if m.start() > 50000:   # stop after scanning enough
        break
