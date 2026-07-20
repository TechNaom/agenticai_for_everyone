"""Find where key financial phrases sit in the cleaned text."""
import re
from pathlib import Path
from src.ingestion.document_loader import _replace_tables, _strip_html, _skip_xbrl_preamble

html   = Path("data/raw/JPM/2026/Q1/10-Q.htm").read_bytes().decode("utf-8", errors="replace")
html, _ = _replace_tables(html)
text   = _strip_html(html)
text   = _skip_xbrl_preamble(text)
total  = len(text)

print(f"Total cleaned text: {total:,} chars\n")

terms = [
    "CONSOLIDATED BALANCE SHEET",
    "CONSOLIDATED STATEMENTS OF INCOME",
    "Management s Discussion",        # apostrophe stripped
    "Management's Discussion",
    "Quantitative and Qualitative",
    "Controls and Procedures",
    "Unregistered Sales",
    "net interest income",
    "net interest margin",
    "NIM",
    "nonperforming",
    "Tier 1",
]

for term in terms:
    positions = [m.start() for m in re.finditer(re.escape(term), text, re.IGNORECASE)]
    if positions:
        pcts = [f"{p/total*100:.0f}%({p:,})" for p in positions[:4]]
        print(f"  {term:<40} {len(positions):>3}x   first-last: {pcts}")
    else:
        print(f"  {term:<40}   0x   NOT FOUND")

# Show a 300-char sample around the LAST "Consolidated Balance Sheet"
print("\n=== Sample around last 'CONSOLIDATED BALANCE SHEET' ===")
m = list(re.finditer("CONSOLIDATED BALANCE SHEET", text, re.IGNORECASE))
if m:
    pos = m[-1].start()
    print(f"Position: {pos:,} ({pos/total*100:.1f}%)")
    print(text[max(0,pos-100):pos+300])

print("\n=== Sample around last 'Management' ===")
m = list(re.finditer(r"Management.{1,10}Discussion", text, re.IGNORECASE))
if m:
    pos = m[-1].start()
    print(f"Position: {pos:,} ({pos/total*100:.1f}%)")
    print(text[max(0,pos-100):pos+400])
