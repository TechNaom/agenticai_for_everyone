"""
End-to-end test of document_loader + chunker using local files.
No network calls needed after download_filings.py has run.
"""
from pathlib import Path
from src.ingestion.document_loader import load_from_path
from src.ingestion.chunker import chunk_filing, chunk_stats

# Test against local JPM Q1 2026 filing
filing_path = Path("data/raw/JPM/2026/Q1/10-Q.htm")
print(f"Loading: {filing_path}  ({filing_path.stat().st_size // 1024} KB)")

sections = load_from_path(
    path=filing_path,
    bank_name="JPMorgan Chase",
    ticker="JPM",
    form_type="10-Q",
    fiscal_year=2026,
    period="Q1",
    period_end="2026-03-31",
)

print(f"\nSections extracted: {len(sections)}")
for s in sections:
    print(f"  [{s.section_id:35s}]  {len(s.text):>7,} chars  |  {len(s.tables)} tables")

# Chunk
print("\nChunking...")
chunks = chunk_filing(sections)
stats  = chunk_stats(chunks)

print(f"\nChunk stats:")
print(f"  Total   : {stats['total']}")
print(f"  Avg     : {stats['avg_chars']} chars")
print(f"  By section : {stats['by_section']}")
print(f"  By type    : {stats['by_type']}")

# Sample 2 MDA narrative chunks
print("\n=== 2 MDA narrative chunks ===")
mda = [c for c in chunks if c.section_name == "MDA" and c.chunk_type == "narrative"]
for c in mda[:2]:
    print(f"\n[{c.chunk_id}]")
    print(c.text[:400])

# Sample 1 financial table chunk
print("\n=== 1 Financial Statements table chunk ===")
fin = [c for c in chunks if c.section_name == "Financial_Statements" and c.chunk_type == "table"]
if fin:
    print(f"\n[{fin[0].chunk_id}]")
    print(fin[0].text[:500])
