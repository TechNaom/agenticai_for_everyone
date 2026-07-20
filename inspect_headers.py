"""
Find every Item header in the JPM filing and show its position + parent context.
This tells us how TOC headers differ from real content headers structurally.
"""
import re, warnings
from pathlib import Path
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

html = Path("data/raw/JPM/2026/Q1/10-Q.htm").read_bytes()
soup = BeautifulSoup(html, "lxml")

_ITEM_HEADER = re.compile(r"^(?:ITEM|Item)\s+(\d+[A-Z]?)\s*[.:]?\s*(.{0,80})$")

# Walk all tags, track byte position via source offset
all_tags = list(soup.find_all(["b", "strong", "span", "div", "p"]))
total    = len(all_tags)

print(f"Total candidate tags: {total}\n")
print(f"{'#':>5}  {'%':>4}  {'item':>6}  {'in_table':>8}  {'depth':>5}  {'parent_chain'}")
print("-" * 90)

count = 0
for i, tag in enumerate(all_tags):
    raw  = re.sub(r"\s+", " ", tag.get_text(separator=" ", strip=True)).strip()
    m    = _ITEM_HEADER.match(raw)
    if not m:
        continue

    item_num  = m.group(1)
    title     = m.group(2).strip()[:40]
    pct       = int(i / total * 100)
    in_table  = bool(tag.find_parent("table"))
    # Parent chain (last 4 ancestors)
    parents   = [p.name for p in tag.parents if p.name][:5]
    depth     = len(parents)

    print(f"{i:>5}  {pct:>3}%  {('Item '+item_num):>6}  {'yes' if in_table else 'no':>8}  {depth:>5}  {' > '.join(parents[:4])}")
    count += 1

print(f"\nTotal Item headers found: {count}")
