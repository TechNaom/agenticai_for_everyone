"""
Chunker for bank filing sections.

Takes FilingSection objects from document_loader.py and splits them into
fixed-size overlapping text chunks with full metadata attached.
Each chunk is self-contained and ready to be embedded + stored in OpenSearch.

Two chunk types:
  - "narrative": split from section prose text
  - "table": one chunk per financial table (preserves structure)
"""

import re
from dataclasses import dataclass, asdict

from src.ingestion.document_loader import FilingSection

# Tuned for financial documents:
# - 800 chars ≈ ~200 tokens — fits comfortably in embedding context
# - 150 char overlap preserves sentence continuity across chunk boundaries
CHUNK_SIZE    = 800
CHUNK_OVERLAP = 150

# Sections worth chunking for RAG (skip exhibits, legal boilerplate)
SECTIONS_TO_INDEX = {"body", "Financial_Statements", "MDA", "Market_Risk", "Risk_Factors"}


@dataclass
class Chunk:
    """A single embeddable unit with full provenance metadata."""
    # Identity
    chunk_id:     str     # "{ticker}_{period_end}_{section_id}_{idx}"
    chunk_type:   str     # "narrative" | "table"
    chunk_index:  int

    # Provenance — used for OpenSearch metadata filters
    bank_name:    str
    ticker:       str
    form_type:    str
    fiscal_year:  int
    period:       str     # "Q1" | "Q2" | "Q3" | "annual"
    period_end:   str     # "2026-03-31"
    section_id:   str     # "Item2_MDA"
    section_name: str     # "MDA"
    source_url:   str

    # Content
    text:         str

    def to_dict(self) -> dict:
        return asdict(self)


# ── Text splitting ─────────────────────────────────────────────────────────────

def _split_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """
    Split text into overlapping chunks, breaking on sentence boundaries where possible.
    Avoids cutting mid-word.
    """
    # Collapse excessive whitespace
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" {2,}", " ", text)
    text = text.strip()

    if len(text) <= chunk_size:
        return [text] if text else []

    chunks = []
    start = 0

    while start < len(text):
        end = start + chunk_size

        if end >= len(text):
            chunks.append(text[start:].strip())
            break

        # Try to break at sentence end (". " or "\n")
        break_pos = max(
            text.rfind(". ", start, end),
            text.rfind("\n", start, end),
        )

        if break_pos <= start:
            break_pos = end  # fallback: hard cut

        chunks.append(text[start:break_pos + 1].strip())
        start = break_pos + 1 - overlap  # step back by overlap

    return [c for c in chunks if len(c) > 50]


# ── Public API ─────────────────────────────────────────────────────────────────

def chunk_section(section: FilingSection) -> list[Chunk]:
    """
    Chunk one FilingSection into narrative + table chunks.
    Returns empty list for sections not in SECTIONS_TO_INDEX.
    """
    if section.section_name not in SECTIONS_TO_INDEX:
        return []

    chunks: list[Chunk] = []
    base_id = f"{section.ticker}_{section.period_end}_{section.section_id}"

    def _make_chunk(text: str, idx: int, chunk_type: str) -> Chunk:
        return Chunk(
            chunk_id=f"{base_id}_{chunk_type}_{idx}",
            chunk_type=chunk_type,
            chunk_index=idx,
            bank_name=section.bank_name,
            ticker=section.ticker,
            form_type=section.form_type,
            fiscal_year=section.fiscal_year,
            period=section.period,
            period_end=section.period_end,
            section_id=section.section_id,
            section_name=section.section_name,
            source_url=section.source_url,
            text=text,
        )

    # 1. Narrative chunks from section prose
    narrative_parts = _split_text(section.text)
    for i, part in enumerate(narrative_parts):
        chunks.append(_make_chunk(part, i, "narrative"))

    # 2. Table chunks — one chunk per table
    for i, table_text in enumerate(section.tables):
        # Large tables: split into sub-chunks keeping header row
        header_row = table_text.split("\n")[0] if "\n" in table_text else ""
        table_parts = _split_text(table_text)
        for j, part in enumerate(table_parts):
            # Prepend header to every sub-chunk so context is self-contained
            text_with_header = f"{header_row}\n{part}" if j > 0 and header_row else part
            chunks.append(_make_chunk(text_with_header, i * 100 + j, "table"))

    return chunks


def chunk_filing(sections: list[FilingSection]) -> list[Chunk]:
    """Chunk all sections of a filing. Skips non-indexed sections automatically."""
    all_chunks: list[Chunk] = []
    for section in sections:
        all_chunks.extend(chunk_section(section))
    return all_chunks


def chunk_stats(chunks: list[Chunk]) -> dict:
    """Summary stats for a chunk set — useful for inspecting output quality."""
    if not chunks:
        return {"total": 0}
    lengths = [len(c.text) for c in chunks]
    by_section = {}
    by_type = {}
    for c in chunks:
        by_section[c.section_name] = by_section.get(c.section_name, 0) + 1
        by_type[c.chunk_type] = by_type.get(c.chunk_type, 0) + 1
    return {
        "total":       len(chunks),
        "avg_chars":   int(sum(lengths) / len(lengths)),
        "min_chars":   min(lengths),
        "max_chars":   max(lengths),
        "by_section":  by_section,
        "by_type":     by_type,
    }
