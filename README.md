# Bank Peer Review

Open-source peer review toolkit for comparing public bank financial results across quarterly, half-yearly, and yearly periods.

The project is intentionally generic. It is not affiliated with, sponsored by, or branded for any employer or bank. It uses public filings and configurable peer groups so contributors can compare any supported banks without exposing internal analysis, private data, or company-specific workflows.

## What We Are Building

- Public-data ingestion from SEC EDGAR filings and XBRL company facts.
- A configurable bank universe, starting with major US banks.
- Normalized financial metrics by bank, period, and filing type.
- Peer comparison views for quarterly, half-yearly, and yearly results.
- A simple API and dashboard for trend charts, side-by-side tables, and source-backed explanations.
- Optional AI/RAG capabilities for narrative filing analysis after the metric pipeline is solid.

## Initial Peer Universe

The default peer set is configurable and starts with:

| Ticker | Bank |
| --- | --- |
| JPM | JPMorgan Chase |
| BAC | Bank of America |
| C | Citigroup |
| WFC | Wells Fargo |
| GS | Goldman Sachs |

The registry also keeps room for additional peers such as Morgan Stanley and other public banks.

## MVP Roadmap

See [ROADMAP.md](ROADMAP.md) for the implementation plan.
See [docs/LANGGRAPH_ORCHESTRATION.md](docs/LANGGRAPH_ORCHESTRATION.md) for the agent workflow design.
See [docs/USER_GUIDE.md](docs/USER_GUIDE.md) for run instructions.
See [docs/TESTING.md](docs/TESTING.md) for testing steps.

## Run The Current App

```powershell
.\.venv-test\Scripts\python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Open:

```text
http://127.0.0.1:8000/dashboard
```

The short version:

1. Local-first data foundation: bank registry, EDGAR/XBRL fetcher, local raw-data cache.
2. Metric normalization: quarterly, half-yearly, and yearly metric tables.
3. Peer comparison API: FastAPI endpoints for banks, periods, metrics, and comparisons.
4. Dashboard: peer selector, metric table, trend charts, and exportable summaries.
5. Optional intelligence layer: source-backed narrative Q&A using filings.
6. Production options: S3/PostgreSQL/OpenSearch/AWS Bedrock for teams that need cloud deployment.

## Current Repository Shape

```text
src/
  ingestion/       EDGAR fetching, filing loading, chunking
  api/             API package placeholder
  agents/          Future analysis/orchestration layer
  db/              Future structured storage layer
tests/             Unit and integration tests
data/raw/          Local sample filings
```

## Local Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set a SEC EDGAR user agent that identifies the open-source app or your contact email. SEC data is public, but requests must include a descriptive user agent.

## Verification

Run unit tests without live network calls:

```powershell
.\.venv\Scripts\python -m pytest tests -q -m "not integration"
```

Integration tests hit public SEC EDGAR endpoints and should be run intentionally:

```powershell
.\.venv\Scripts\python -m pytest tests -q -m integration
```
