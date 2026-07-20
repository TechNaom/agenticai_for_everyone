"""
Document loader for SEC EDGAR 10-Q / 10-K iXBRL filings.

Uses Python's built-in html.parser (streaming, O(n) memory) instead of
regex on the full string or BeautifulSoup DOM — both OOM on 9MB iXBRL files.

Pipeline:
  1. Stream-parse HTML → collect text tokens (skip script/style/xbrl)
  2. Join tokens, collapse whitespace
  3. Skip XBRL metadata preamble + visual TOC (~first 8K chars)
  4. Return one FilingSection with clean body text
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

import boto3

from src.config import settings

s3 = boto3.client("s3", region_name=settings.aws_region)


@dataclass
class FilingSection:
    bank_name:    str
    ticker:       str
    form_type:    str
    fiscal_year:  int
    period:       str       # "Q1" | "Q2" | "Q3" | "annual"
    period_end:   str       # "2026-03-31"
    section_id:   str
    section_name: str
    text:         str
    tables:       list[str] = field(default_factory=list)
    source_url:   str = ""


# ── Streaming HTML text extractor ────────────────────────────────────────────

# Tags whose text content we discard entirely
_SKIP_TAGS = frozenset({
    "script", "style", "head", "meta", "link", "noscript",
    # XBRL inline tags — namespace prefixes get lowercased by HTMLParser
    "ix:header", "ix:hidden", "ix:nonnumeric", "ix:nonfraction",
    "xbrli:xbrl", "xbrli:context", "xbrli:unit",
})

# Any tag starting with these prefixes is XBRL metadata
_XBRL_PREFIXES = ("ix:", "xbrli:", "xbrldi:", "link:", "xlink:", "dei:", "us-gaap:")


class _TextExtractor(HTMLParser):
    """Streaming HTML → plain text. Skips script/style/XBRL metadata tags."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth  = 0    # nesting depth inside a skip tag
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        tl = tag.lower()
        if tl in _SKIP_TAGS or any(tl.startswith(p) for p in _XBRL_PREFIXES):
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        tl = tag.lower()
        if tl in _SKIP_TAGS or any(tl.startswith(p) for p in _XBRL_PREFIXES):
            self._skip_depth = max(0, self._skip_depth - 1)
        # Insert newline after block-level tags for readability
        if tl in {"tr", "p", "div", "h1", "h2", "h3", "h4", "li"}:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            t = data.strip()
            if t:
                self._parts.append(t)

    def get_text(self) -> str:
        raw = " ".join(self._parts)
        raw = re.sub(r" {2,}", " ", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw)
        return raw.strip()


def _extract_text(html_bytes: bytes) -> str:
    parser = _TextExtractor()
    # Feed in 64KB chunks to keep peak memory low
    chunk_size = 65_536
    html_str   = html_bytes.decode("utf-8", errors="replace")
    for i in range(0, len(html_str), chunk_size):
        parser.feed(html_str[i : i + chunk_size])
    parser.close()
    return parser.get_text()


# ── Preamble skip ─────────────────────────────────────────────────────────────

# After XBRL metadata is stripped, the visual TOC occupies roughly the first
# 8K characters of extracted text (confirmed via inspect_text.py on JPM Q1 2026).
_TOC_SKIP = 8_000

_ANCHOR_RE = re.compile(
    r"JPMorgan Chase|Bank of America|Goldman Sachs|Morgan Stanley|"
    r"Wells Fargo|Citigroup|PART\s+I\b|CONSOLIDATED",
    re.IGNORECASE,
)


def _skip_preamble(text: str) -> str:
    m = _ANCHOR_RE.search(text)
    if m:
        text = text[m.start():]
    return text[_TOC_SKIP:] if len(text) > _TOC_SKIP else text


# ── Public API ────────────────────────────────────────────────────────────────

def load_from_path(
    path: Path | str,
    bank_name: str,
    ticker: str,
    form_type: str,
    fiscal_year: int,
    period: str,
    period_end: str,
) -> list[FilingSection]:
    return _parse(
        Path(path).read_bytes(),
        bank_name=bank_name, ticker=ticker, form_type=form_type,
        fiscal_year=fiscal_year, period=period, period_end=period_end,
        source_url=str(path),
    )


def load_from_s3(
    s3_key: str,
    bank_name: str,
    ticker: str,
    form_type: str,
    fiscal_year: int,
    period: str,
    period_end: str,
) -> list[FilingSection]:
    obj = s3.get_object(Bucket=settings.s3_bucket, Key=s3_key)
    return _parse(
        obj["Body"].read(),
        bank_name=bank_name, ticker=ticker, form_type=form_type,
        fiscal_year=fiscal_year, period=period, period_end=period_end,
        source_url=f"s3://{settings.s3_bucket}/{s3_key}",
    )


def _parse(
    html_bytes: bytes,
    bank_name: str, ticker: str, form_type: str,
    fiscal_year: int, period: str, period_end: str,
    source_url: str,
) -> list[FilingSection]:
    text = _extract_text(html_bytes)
    text = _skip_preamble(text)

    return [FilingSection(
        bank_name=bank_name, ticker=ticker,
        form_type=form_type, fiscal_year=fiscal_year,
        period=period, period_end=period_end,
        section_id="body", section_name="body",
        text=text, tables=[],
        source_url=source_url,
    )]
