# Bank Peer Review — System Architecture

**Scope:** Global banks (SEC 10-Q / 10-K / 8-K filings)  
**Ingestion:** Scheduled auto-fetch from SEC EDGAR + manual S3 upload  
**Dashboard:** NL Q&A + Key metrics + Peer comparison reports + Trend charts

---

## High-Level Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                        INGESTION LAYER                                │
│                                                                        │
│  SEC EDGAR API ──┐                                                     │
│  (scheduled)     ├──► S3 (raw docs) ──► Document Processor           │
│  Manual Upload ──┘         │              (LangChain loaders)         │
│                             │                    │                     │
│                             │            ┌───────┴──────────┐         │
│                             │            │                  │         │
│                             │       Metric Extractor   Chunker        │
│                             │       (structured)       (semantic)     │
│                             │            │                  │         │
└─────────────────────────────┼────────────┼──────────────────┼─────────┘
                              │            │                  │
┌─────────────────────────────┼────────────┼──────────────────┼─────────┐
│                        STORAGE LAYER     │                  │         │
│                             │            ▼                  ▼         │
│                        S3 Archive    RDS PostgreSQL    OpenSearch      │
│                        (raw PDFs)    (metrics table)   (vector store) │
│                                      NIM, ROE, NPA,    embeddings +   │
│                                      CASA, EPS, etc.   metadata       │
└──────────────────────────────────────────────────────────────────────┘
                                             │                  │
┌────────────────────────────────────────────┼──────────────────┼───────┐
│                     INTELLIGENCE LAYER     │                  │       │
│                                            │                  │       │
│   LangGraph Orchestrator                   │                  │       │
│   ┌─────────────────────────┐              │                  │       │
│   │  [Query Router]         │◄─────────────┘                  │       │
│   │       │                 │                                  │       │
│   │  ┌────┴──────────────┐  │                                  │       │
│   │  │ Metric Retriever  │◄─┼──────────────────────────────────┘       │
│   │  │ (RAG + hybrid     │  │                                          │
│   │  │  search)          │  │   AWS Bedrock (Claude claude-sonnet-4-6)        │
│   │  └────┬──────────────┘  │◄──── LLM Calls (analysis, comparison,   │
│   │       │                 │       report generation)                  │
│   │  [Comparison Agent]     │                                          │
│   │  [Report Generator]     │                                          │
│   └─────────────────────────┘                                          │
└──────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────┼────────────────────────────────────────┐
│                        API LAYER          │                           │
│                                           ▼                           │
│              FastAPI on ECS / Lambda                                  │
│              /query   — NL Q&A                                        │
│              /compare — bank vs bank, period vs period                │
│              /report  — generate PDF comparison report                │
│              /metrics — structured metric data for charts             │
└──────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────┼────────────────────────────────────────┐
│                      DASHBOARD LAYER      │                           │
│                                           ▼                           │
│              React (or Streamlit for PoC)                             │
│              ├── NL Q&A chat interface                                │
│              ├── Metric comparison tables (NIM, ROE, NPA, CASA)      │
│              ├── Trend charts (QoQ, YoY per bank per metric)          │
│              └── Downloadable PDF peer comparison reports             │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Component Breakdown

### 1. Ingestion Layer

| Component | Technology | Purpose |
|-----------|-----------|---------|
| SEC EDGAR fetcher | Python + `requests` + AWS EventBridge | Auto-fetch 10-Q/10-K/8-K on schedule |
| Manual upload | S3 presigned URL + Lambda trigger | Drop-in PDFs for any bank |
| Document loader | LangChain `PyPDFLoader` / `UnstructuredLoader` | Parse PDFs to text |
| Metric extractor | Bedrock Claude + Pydantic | Pull NIM, ROE, NPA, CASA into RDS |
| Chunker | LangChain `RecursiveCharacterTextSplitter` (with custom financial clause splitter) | Semantic chunks with overlap |
| Embedder | AWS Bedrock Titan `amazon.titan-embed-text-v1` | Generate embeddings |
| Vector upsert | OpenSearch (k-NN + BM25) | Store chunks with metadata |

### 2. Metadata Schema (Critical — drives all filtering)

Every chunk stored in OpenSearch gets this metadata:

```json
{
  "bank_name":    "JPMorgan Chase",
  "ticker":       "JPM",
  "doc_type":     "10-Q",
  "fiscal_year":  2024,
  "period":       "Q3",
  "period_end":   "2024-09-30",
  "filing_url":   "https://sec.gov/...",
  "section":      "Risk Factors",
  "chunk_index":  12,
  "ingested_at":  "2024-11-01T00:00:00Z"
}
```

### 3. Intelligence Layer (LangGraph)

```
User Query
    │
    ▼
[Query Router Node]
    ├── metric question?    ──► [SQL Retriever]  ──► RDS metrics table
    ├── document question?  ──► [RAG Retriever]  ──► OpenSearch
    └── comparison?         ──► [Comparison Agent] ──► both sources
                                        │
                                   [LLM Analyst]  (Bedrock Claude)
                                        │
                                [Structured Output]
                                        │
                              Pydantic response model
```

### 4. Storage Layer

| Store | Service | What lives here |
|-------|---------|----------------|
| Raw documents | S3 | Original PDFs, HTML filings |
| Vector embeddings | OpenSearch (k-NN) | Chunked text + metadata |
| Structured metrics | RDS PostgreSQL | Extracted NIM, ROE, NPA, CASA, EPS by bank+period |
| Checkpoint store | RDS PostgreSQL | LangGraph conversation state |
| Audit logs | CloudWatch + S3 | All LLM calls, retrieved chunks, decisions |

### 5. API Layer

| Endpoint | Input | Output |
|----------|-------|--------|
| `POST /query` | `{question, bank_filter?, period_filter?}` | NL answer + source citations |
| `POST /compare` | `{bank_a, bank_b, metrics[], periods[]}` | Side-by-side structured comparison |
| `POST /report` | `{banks[], period, format}` | PDF/DOCX peer comparison report |
| `GET /metrics` | `?bank=JPM&from=2023Q1&to=2024Q3` | JSON time-series for charts |
| `POST /ingest` | `{file, bank_name, doc_type, period}` | Manual document ingestion trigger |

---

## Data Flow: End-to-End

```
1. SEC EDGAR releases JPMorgan Q3 10-Q
2. EventBridge triggers Lambda fetcher → downloads PDF → uploads to S3
3. S3 event triggers ingestion Lambda:
   a. LangChain loads + parses PDF
   b. Claude extracts structured metrics → writes to RDS (NIM=3.1%, ROE=17.2%...)
   c. Text chunked → embedded (Bedrock Titan) → upserted to OpenSearch with metadata
4. User asks: "How does JPMorgan's NIM compare to Bank of America in Q3 2024?"
5. LangGraph Query Router identifies: comparison query, metric = NIM, period = Q3 2024
6. Metric Retriever fetches from RDS: JPM NIM=3.1%, BAC NIM=2.8%
7. RAG Retriever fetches relevant context chunks from OpenSearch (filtered by bank + period)
8. Claude synthesizes answer with data + citations
9. Dashboard renders answer + trend chart
```

---

## Tech Stack Summary

| Layer | Technology |
|-------|-----------|
| LLM | AWS Bedrock — Claude claude-sonnet-4-6 (analysis) |
| Embeddings | AWS Bedrock — Titan Embed Text v1 |
| Orchestration | LangGraph (stateful agents) + LangChain (loaders, retrievers, chains) |
| Vector store | AWS OpenSearch (k-NN + BM25 hybrid) |
| Structured store | AWS RDS PostgreSQL |
| Raw storage | AWS S3 |
| Compute | AWS Lambda (ingestion, API) + ECS (long-running agents) |
| Scheduling | AWS EventBridge |
| API | FastAPI |
| Dashboard | React + Recharts (or Streamlit for PoC) |
| IaC | Terraform |
| Observability | CloudWatch + LangSmith (dev) |

---

## Build Phases

See [PROJECT_PHASES.md](PROJECT_PHASES.md) for sequenced implementation plan.
