# Bank Peer Review Roadmap

This roadmap keeps the project generic, public-data based, and open-source friendly. Cloud services and LLMs are useful later, but the first useful version should run locally and prove the peer-review workflow.

## Guiding Principles

- Use only public filings, public market data, or user-supplied documents.
- Keep peer groups configurable; do not hard-code an employer-specific lens.
- Store source URLs and filing metadata with every extracted metric.
- Start deterministic: structured XBRL metrics first, AI extraction later.
- Make cloud infrastructure optional, not required for local contributors.

## Phase 1: Local Data Foundation

Goal: fetch and organize public filings and XBRL facts for a configurable bank set.

- Define a reusable bank registry with ticker, CIK, display name, and peer-set tags.
- Fetch recent 10-Q and 10-K filing metadata from SEC EDGAR.
- Download filing HTML into `data/raw/{ticker}/{year}/{period}/`.
- Pull XBRL company facts for reliable baseline metrics.
- Add tests for period classification, bank registry, and filing metadata parsing.

Deliverable: local data exists for the default peer set and can be reproduced by any contributor.

## Phase 2: Metric Normalization

Goal: convert raw XBRL facts into comparable peer-review tables.

- Create a normalized metric schema: ticker, metric, value, unit, period, fiscal year, form type, filing date, source accession.
- Support quarterly, half-yearly, trailing-twelve-month, and annual views.
- Compute derived values where safe, such as half-year totals from Q1 plus Q2.
- Flag metrics that require filing-text extraction rather than standard XBRL.
- Export local tables as SQLite and CSV before adding heavier databases.

Deliverable: a repeatable metric dataset for peer comparison.

## Phase 3: Comparison API

Goal: expose the normalized data through simple endpoints.

- `GET /banks`
- `GET /periods`
- `GET /metrics`
- `POST /compare`
- `GET /trends`
- `GET /sources`

Deliverable: FastAPI service that powers dashboards and notebooks.

## Phase 4: Dashboard

Goal: build the first usable product experience.

- Bank multi-select with saved peer sets.
- Period controls for quarterly, half-yearly, and yearly views.
- Metric comparison table with deltas and rank ordering.
- Trend charts for selected metrics.
- Source drilldown to the underlying filing.
- Export to CSV or PDF.

Deliverable: a local web dashboard that lets users compare banks without writing code.

## Phase 5: Narrative Intelligence

Goal: add source-backed filing analysis after the structured metric pipeline is trustworthy.

- Chunk filing text with bank, period, filing, and section metadata.
- Add local vector search first where possible.
- Add optional hosted vector stores later.
- Generate cited explanations for questions such as margin drivers, deposit trends, and risk commentary.
- Keep all generated analysis traceable to public source filings.

Deliverable: Q&A and narrative peer summaries with citations.

## Phase 6: Production Options

Goal: support teams that want hosted infrastructure.

- S3 for raw filings.
- PostgreSQL for normalized metrics.
- OpenSearch or another vector store for filing chunks.
- Scheduled ingestion.
- Observability, cost controls, and deployment documentation.

Deliverable: optional deployment path without making local development harder.

## Immediate Implementation Order

1. Centralize the bank registry.
2. Keep the existing EDGAR fetcher working against that registry.
3. Add a local storage mode so S3 is optional.
4. Add metric normalization from XBRL facts.
5. Add the first `/compare` API over local data.
