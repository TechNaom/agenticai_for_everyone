# RAG & Vector Databases — Banking/Finance Deep-Dive

**Status:** `[ ] Not started`  
**Banking Angle:** Document intelligence — loan agreements, regulatory filings (10-K, Basel III), internal policy retrieval, KYC document Q&A.

---

## Architecture Overview

```
[Source Docs] --> [Chunker] --> [Embedder] --> [Vector Store]
                                                     |
[User Query] --> [Query Encoder] --> [Retriever] ---+
                                          |
                                   [Re-ranker]
                                          |
                                   [LLM Generator]
                                          |
                                   [Structured Output]
```

---

## 1. Hybrid Search (BM25 + Dense Vectors)

**Why it matters in banking:** Financial documents contain precise terminology (CUSIP, ISIN, Basel Tier-1) where keyword precision beats semantic similarity. Pure dense-vector search misses exact clause matches.

### Pattern: Reciprocal Rank Fusion (RRF)

```python
def hybrid_search(query: str, k: int = 10) -> list[Document]:
    dense_results = vector_store.similarity_search(query, k=k)
    sparse_results = bm25_index.search(query, k=k)
    return reciprocal_rank_fusion([dense_results, sparse_results], k=k)

def reciprocal_rank_fusion(result_lists: list, k: int = 60) -> list:
    scores: dict[str, float] = {}
    for results in result_lists:
        for rank, doc in enumerate(results):
            doc_id = doc.metadata["id"]
            scores[doc_id] = scores.get(doc_id, 0) + 1 / (rank + k)
    return sorted(scores.items(), key=lambda x: x[1], reverse=True)
```

### AWS Option
- **OpenSearch** on AWS supports both BM25 and k-NN (HNSW) natively — single service, no fan-out.

---

## 2. Chunking Strategies for Financial Documents

**Problem:** Standard recursive character splitting destroys table structure in financial filings.

### Strategy by document type

| Document Type | Recommended Chunker | Reason |
|---------------|--------------------|-|
| Loan agreements | Clause-level (regex on section headers) | Preserves legal context |
| 10-K / Annual reports | Hierarchical (section → paragraph) | Keeps financial narrative intact |
| Basel / Risk reports | Table-aware (camelot/pdfplumber) | Tables are the data |
| Policy documents | Semantic (sentence-transformers) | Dense prose |

### Clause-level chunker example

```python
import re

def chunk_loan_agreement(text: str) -> list[str]:
    # Split on numbered sections: "1.", "2.1", "Article III"
    pattern = r'(?=\b(?:Article\s+[IVXLC]+|\d+(?:\.\d+)*\.)\s)'
    chunks = re.split(pattern, text)
    return [c.strip() for c in chunks if len(c.strip()) > 100]
```

---

## 3. Re-ranking with Cross-Encoders

**Why:** Bi-encoders (used in retrieval) trade accuracy for speed. For compliance-critical retrieval, re-rank the top-k with a cross-encoder.

```python
from sentence_transformers import CrossEncoder

reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")

def rerank(query: str, candidates: list[Document], top_n: int = 3) -> list[Document]:
    pairs = [(query, doc.page_content) for doc in candidates]
    scores = reranker.predict(pairs)
    ranked = sorted(zip(candidates, scores), key=lambda x: x[1], reverse=True)
    return [doc for doc, _ in ranked[:top_n]]
```

**Bedrock option:** Use Cohere Rerank on Bedrock — no model hosting needed.

---

## 4. PII-Aware Vector Stores

**Banking requirement:** Customer PII (SSN, account numbers, DOB) must never be stored in plaintext in embeddings or metadata.

### Approach
1. **Pre-embed redaction** — run a NER model (spaCy / AWS Comprehend) to redact PII before chunking.
2. **Metadata encryption** — encrypt sensitive metadata fields at the application layer before upsert.
3. **Field-level access control** — use namespace/tenant isolation in the vector store.

```python
import boto3

comprehend = boto3.client("comprehend")

def redact_pii(text: str) -> str:
    response = comprehend.detect_pii_entities(Text=text, LanguageCode="en")
    entities = sorted(response["Entities"], key=lambda e: e["BeginOffset"], reverse=True)
    for entity in entities:
        text = text[:entity["BeginOffset"]] + f"[{entity['Type']}]" + text[entity["EndOffset"]:]
    return text
```

---

## 5. pgvector vs. Pinecone vs. OpenSearch on AWS

| | pgvector (RDS/Aurora) | Pinecone | OpenSearch k-NN |
|--|--|--|--|
| **Data residency** | Full control (your VPC) | SaaS (check region) | Full control (your VPC) |
| **Hybrid search** | Needs manual BM25 layer | Built-in | Built-in |
| **Scale** | ~10M vectors comfortably | 100M+ | 10M–100M |
| **Operational overhead** | Low (managed RDS) | None | Medium |
| **Best for banking** | Greenfield, small-medium scale | If data residency allows | Large-scale, hybrid search |

---

## Key Trade-offs

| Decision | Options | Banking Recommendation |
|----------|---------|----------------------|
| Vector store | pgvector vs OpenSearch vs Pinecone | pgvector for <10M docs in VPC; OpenSearch for hybrid at scale |
| Chunking | Fixed-size vs semantic vs clause-level | Clause-level for legal docs; table-aware for filings |
| Re-ranking | Skip vs cross-encoder vs Cohere | Always re-rank for compliance Q&A |
| PII handling | Post-query filter vs pre-embed redaction | Pre-embed redaction — don't let PII enter the store |

---

## Next Steps

- [ ] Choose vector store based on data volume and residency requirements
- [ ] Build clause-level chunker for your primary document type
- [ ] Set up PII redaction pipeline using AWS Comprehend
- [ ] Implement hybrid search with RRF
- [ ] Add cross-encoder re-ranking for production retrieval

---

**Next topic:** [02_LLM_Orchestration.md](02_LLM_Orchestration.md)
