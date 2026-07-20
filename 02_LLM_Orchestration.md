# LLM Orchestration (LangGraph) — Banking/Finance Deep-Dive

**Status:** `[ ] Not started`  
**Banking Angle:** Multi-step workflows — credit analysis pipelines, fraud investigation chains, regulatory report generation.

---

## Why LangGraph over LangChain Chains

| | LangChain LCEL Chains | LangGraph |
|--|--|--|
| State management | Stateless per invocation | Persistent state across nodes |
| Branching | Limited (RunnableBranch) | First-class conditional edges |
| Human-in-the-loop | Bolted on | Native interrupt/resume |
| Long-running workflows | Poor | Designed for it |
| Auditability | Chain logs | Full graph execution trace |

**For banking:** LangGraph's stateful graphs + interrupt support maps directly to compliance checkpoints and approval workflows.

---

## Core Concepts

```
Nodes  = Python functions (LLM calls, tool calls, business logic)
Edges  = Transitions between nodes (conditional or unconditional)
State  = TypedDict shared across all nodes in the graph
Graph  = StateGraph compiled into a runnable
```

---

## 1. Credit Analysis Pipeline

### State definition

```python
from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
import operator

class CreditAnalysisState(TypedDict):
    applicant_id: str
    raw_documents: list[str]
    extracted_financials: dict
    credit_score: float | None
    risk_flags: list[str]
    analyst_notes: str
    decision: str | None          # "approve" | "decline" | "refer"
    human_review_required: bool
```

### Graph nodes

```python
from langchain_aws import ChatBedrock
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

llm = ChatBedrock(model_id="anthropic.claude-sonnet-4-6", region_name="us-east-1")

def extract_financials(state: CreditAnalysisState) -> CreditAnalysisState:
    prompt = f"Extract: revenue, EBITDA, debt ratios from:\n{state['raw_documents']}"
    result = llm.invoke(prompt)
    return {"extracted_financials": parse_financials(result.content)}

def score_credit(state: CreditAnalysisState) -> CreditAnalysisState:
    financials = state["extracted_financials"]
    score = compute_score(financials)          # your scoring model
    flags = detect_risk_flags(financials)
    return {"credit_score": score, "risk_flags": flags}

def route_decision(state: CreditAnalysisState) -> str:
    if state["credit_score"] > 750 and not state["risk_flags"]:
        return "auto_approve"
    elif state["credit_score"] < 500:
        return "auto_decline"
    else:
        return "human_review"

def auto_approve(state: CreditAnalysisState) -> CreditAnalysisState:
    return {"decision": "approve", "human_review_required": False}

def flag_for_human(state: CreditAnalysisState) -> CreditAnalysisState:
    return {"human_review_required": True}
```

### Graph assembly

```python
checkpointer = MemorySaver()  # swap for SqliteSaver / PostgresSaver in prod

builder = StateGraph(CreditAnalysisState)
builder.add_node("extract", extract_financials)
builder.add_node("score", score_credit)
builder.add_node("auto_approve", auto_approve)
builder.add_node("human_review", flag_for_human)

builder.set_entry_point("extract")
builder.add_edge("extract", "score")
builder.add_conditional_edges("score", route_decision, {
    "auto_approve": "auto_approve",
    "auto_decline": END,
    "human_review": "human_review",
})
builder.add_edge("auto_approve", END)
builder.add_edge("human_review", END)

graph = builder.compile(checkpointer=checkpointer)
```

---

## 2. Human-in-the-Loop Checkpoints

**Banking requirement:** Decisions above a risk threshold MUST have a documented human approval. LangGraph's `interrupt_before` enables this natively.

```python
graph = builder.compile(
    checkpointer=checkpointer,
    interrupt_before=["human_review"]   # pause before this node
)

# Run until interrupt
config = {"configurable": {"thread_id": "applicant-12345"}}
result = graph.invoke({"applicant_id": "12345", ...}, config=config)

# --- Human reviews state, adds notes ---

# Resume with human input
graph.update_state(config, {"analyst_notes": "Approved after reviewing Q3 report"})
final = graph.invoke(None, config=config)   # continues from checkpoint
```

**Audit trail:** Every state transition is checkpointed. Full replay of any decision is possible.

---

## 3. Structured Output Enforcement (Pydantic)

**Why:** Downstream systems (core banking, risk DB) need deterministic field schemas, not free-text.

```python
from pydantic import BaseModel, Field
from langchain_core.output_parsers import PydanticOutputParser

class CreditDecision(BaseModel):
    decision: str = Field(description="approve | decline | refer")
    credit_limit: float | None = Field(description="Approved limit in USD")
    conditions: list[str] = Field(description="Conditions attached to approval")
    risk_factors: list[str] = Field(description="Key risks identified")
    confidence: float = Field(ge=0.0, le=1.0, description="Model confidence score")

parser = PydanticOutputParser(pydantic_object=CreditDecision)
structured_llm = llm.with_structured_output(CreditDecision)
```

---

## 4. Observability in Regulated Environments

**Requirements:** Full trace of every LLM call, token counts, latency — for audit and cost attribution.

### LangSmith (quickest)

```python
import os
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_API_KEY"] = "..."
os.environ["LANGCHAIN_PROJECT"] = "credit-analysis-prod"
```

### OpenTelemetry (self-hosted, VPC-safe)

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

provider = TracerProvider()
provider.add_span_processor(
    BatchSpanProcessor(OTLPSpanExporter(endpoint="http://otel-collector:4317"))
)
trace.set_tracer_provider(provider)
```

Use OTEL when LangSmith SaaS doesn't meet data residency requirements.

---

## Key Trade-offs

| Decision | Options | Recommendation |
|----------|---------|----------------|
| Orchestration framework | LangChain vs LangGraph vs raw SDK | LangGraph for any workflow with branching or human approval |
| Checkpointing backend | MemorySaver vs SqliteSaver vs PostgresSaver | PostgresSaver for production (durable, queryable) |
| Structured output | `with_structured_output` vs LCEL parser | `with_structured_output` — fewer failure modes |
| Observability | LangSmith vs OTEL | OTEL if strict data residency; LangSmith for speed |

---

## Next Steps

- [ ] Define TypedDict state schema for your primary workflow
- [ ] Map workflow steps to LangGraph nodes + conditional edges
- [ ] Identify compliance checkpoints → add `interrupt_before`
- [ ] Define Pydantic output models for all LLM nodes
- [ ] Wire up OTEL exporter to internal observability stack

---

**Next topic:** [03_Multi_Agent_Systems.md](03_Multi_Agent_Systems.md)
