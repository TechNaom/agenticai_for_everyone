# Multi-Agent Systems — Banking/Finance Deep-Dive

**Status:** `[ ] Not started`  
**Banking Angle:** Autonomous risk assessment, trade surveillance, dispute resolution orchestration.

---

## Agent Topology Patterns

```
Pattern 1: Supervisor / Worker
  [Supervisor Agent]
      ├── [Data Analyst Agent]
      ├── [Compliance Checker Agent]
      └── [Report Writer Agent]

Pattern 2: Peer-to-Peer Mesh
  [Agent A] <---> [Agent B]
      ^                ^
      └──── [Agent C] ─┘

Pattern 3: Hierarchical (recommended for banking)
  [Orchestrator]
      ├── [Risk Assessment Team]
      │       ├── [Market Risk Agent]
      │       └── [Credit Risk Agent]
      └── [Compliance Team]
              ├── [AML Agent]
              └── [Regulatory Reporter Agent]
```

**Banking recommendation:** Use hierarchical supervisor pattern. Each team has a local supervisor; a top-level orchestrator coordinates teams. This maps to org structure and isolates blast radius of agent failures.

---

## 1. Supervisor / Worker Pattern with LangGraph

```python
from langgraph.graph import StateGraph, END
from langchain_aws import ChatBedrock
from typing import TypedDict, Literal

llm = ChatBedrock(model_id="anthropic.claude-sonnet-4-6", region_name="us-east-1")

class TradeAlert(TypedDict):
    trade_id: str
    raw_data: dict
    market_risk_report: str | None
    aml_flags: list[str]
    compliance_verdict: str | None
    next_agent: str

def supervisor(state: TradeAlert) -> TradeAlert:
    """Routes to the right specialist based on current state."""
    if state["market_risk_report"] is None:
        return {"next_agent": "market_risk"}
    if not state["aml_flags"]:
        return {"next_agent": "aml_checker"}
    if state["compliance_verdict"] is None:
        return {"next_agent": "compliance"}
    return {"next_agent": "END"}

def market_risk_agent(state: TradeAlert) -> TradeAlert:
    result = llm.invoke(f"Analyze market risk for trade: {state['raw_data']}")
    return {"market_risk_report": result.content}

def aml_agent(state: TradeAlert) -> TradeAlert:
    result = llm.invoke(f"Check AML indicators for: {state['raw_data']}")
    flags = extract_flags(result.content)
    return {"aml_flags": flags}

def compliance_agent(state: TradeAlert) -> TradeAlert:
    context = f"Risk: {state['market_risk_report']}\nAML: {state['aml_flags']}"
    result = llm.invoke(f"Final compliance verdict based on:\n{context}")
    return {"compliance_verdict": result.content}

# Build graph
builder = StateGraph(TradeAlert)
builder.add_node("supervisor", supervisor)
builder.add_node("market_risk", market_risk_agent)
builder.add_node("aml_checker", aml_agent)
builder.add_node("compliance", compliance_agent)

builder.set_entry_point("supervisor")
builder.add_conditional_edges("supervisor", lambda s: s["next_agent"], {
    "market_risk": "market_risk",
    "aml_checker": "aml_checker",
    "compliance": "compliance",
    "END": END,
})
# All workers return to supervisor
for node in ["market_risk", "aml_checker", "compliance"]:
    builder.add_edge(node, "supervisor")

graph = builder.compile()
```

---

## 2. Agent Memory Architecture

```
┌─────────────────────────────────────────────────┐
│              Agent Memory Types                 │
├──────────────┬──────────────┬───────────────────┤
│   In-context │   Episodic   │    Semantic        │
│   (scratchpad│  (per-thread │  (shared KB /      │
│    this run) │   history)   │   vector store)    │
├──────────────┼──────────────┼───────────────────┤
│ Current task │ Past decisions│ Domain knowledge  │
│ reasoning    │ for this case│ policies, rules    │
│ tool results │              │ precedents         │
└──────────────┴──────────────┴───────────────────┘
```

### Semantic memory (shared across agents)

```python
from langchain_aws import BedrockEmbeddings
from langchain_community.vectorstores import OpenSearchVectorSearch

embeddings = BedrockEmbeddings(model_id="amazon.titan-embed-text-v1")

shared_kb = OpenSearchVectorSearch(
    index_name="banking-policies",
    embedding_function=embeddings,
    opensearch_url="https://your-opensearch-domain.us-east-1.es.amazonaws.com",
)

def policy_lookup_tool(query: str) -> str:
    docs = shared_kb.similarity_search(query, k=3)
    return "\n\n".join(d.page_content for d in docs)
```

---

## 3. CrewAI for Role-Based Agent Teams

**Use case:** Regulatory report generation — analyst gathers data, reviewer checks accuracy, compliance officer signs off.

```python
from crewai import Agent, Task, Crew, Process
from langchain_aws import ChatBedrock

llm = ChatBedrock(model_id="anthropic.claude-sonnet-4-6")

analyst = Agent(
    role="Financial Analyst",
    goal="Extract and summarize key financial metrics from source documents",
    backstory="Expert in reading 10-K filings and Basel reports",
    llm=llm,
    tools=[rag_search_tool, calculator_tool],
    verbose=True,
)

reviewer = Agent(
    role="Senior Risk Reviewer",
    goal="Verify analyst findings for accuracy and flag inconsistencies",
    backstory="15 years in risk management, focused on data quality",
    llm=llm,
    tools=[rag_search_tool],
    verbose=True,
)

compliance_officer = Agent(
    role="Compliance Officer",
    goal="Ensure report meets regulatory requirements and approve for submission",
    backstory="Specialist in Basel III, DORA, and MiFID II requirements",
    llm=llm,
    tools=[policy_lookup_tool],
    verbose=True,
)

# Define tasks
analysis_task = Task(
    description="Analyze Q3 financials and produce a structured risk summary",
    agent=analyst,
    expected_output="Structured JSON with revenue, risk metrics, and anomalies",
)

review_task = Task(
    description="Review analyst output for accuracy. Flag any discrepancies.",
    agent=reviewer,
    expected_output="Reviewed report with reviewer sign-off or flagged issues",
    context=[analysis_task],
)

compliance_task = Task(
    description="Check report against Basel III requirements. Approve or escalate.",
    agent=compliance_officer,
    expected_output="Compliance verdict with regulatory reference citations",
    context=[analysis_task, review_task],
)

crew = Crew(
    agents=[analyst, reviewer, compliance_officer],
    tasks=[analysis_task, review_task, compliance_task],
    process=Process.sequential,   # or Process.hierarchical
    verbose=True,
)

result = crew.kickoff()
```

---

## 4. Auditability — Logging Every Agent Decision

**Banking requirement:** Every agent action must be logged for regulatory review. No black boxes.

```python
import json
import boto3
from datetime import datetime, timezone

cloudwatch = boto3.client("logs", region_name="us-east-1")

def audit_log(
    agent_name: str,
    action: str,
    input_data: dict,
    output_data: dict,
    thread_id: str,
) -> None:
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "thread_id": thread_id,
        "agent": agent_name,
        "action": action,
        "input": input_data,
        "output": output_data,
    }
    cloudwatch.put_log_events(
        logGroupName="/ai-agents/trade-surveillance",
        logStreamName=thread_id,
        logEvents=[{
            "timestamp": int(datetime.now(timezone.utc).timestamp() * 1000),
            "message": json.dumps(event),
        }],
    )
```

**Also consider:** AWS CloudTrail for API-level audit, S3 for long-term log archival (7-year retention for banking).

---

## 5. Guardrails: Output Validation & Circuit Breakers

```python
from pydantic import BaseModel, validator
import re

class AgentOutput(BaseModel):
    verdict: str
    reasoning: str
    confidence: float

    @validator("verdict")
    def verdict_must_be_valid(cls, v):
        allowed = {"approve", "decline", "escalate", "refer"}
        if v.lower() not in allowed:
            raise ValueError(f"Invalid verdict '{v}'. Must be one of {allowed}")
        return v.lower()

    @validator("reasoning")
    def no_pii_in_reasoning(cls, v):
        # Rough SSN / account number check
        if re.search(r"\b\d{3}-\d{2}-\d{4}\b|\b\d{10,16}\b", v):
            raise ValueError("Reasoning contains potential PII — redact before logging")
        return v

# Circuit breaker: abort if agent loops more than N times
class AgentCircuitBreaker:
    def __init__(self, max_iterations: int = 10):
        self.count = 0
        self.max = max_iterations

    def tick(self, agent_name: str) -> None:
        self.count += 1
        if self.count > self.max:
            raise RuntimeError(f"Circuit breaker: {agent_name} exceeded {self.max} iterations")
```

---

## Key Trade-offs

| Decision | Options | Banking Recommendation |
|----------|---------|----------------------|
| Topology | Supervisor vs mesh vs hierarchical | Hierarchical — maps to org, isolates failures |
| Framework | LangGraph vs CrewAI vs raw SDK | LangGraph for complex state; CrewAI for role-based teams |
| Memory | In-context only vs episodic vs semantic | All three — semantic KB shared, episodic per case |
| Audit logging | LangSmith vs CloudWatch vs custom | CloudWatch + S3 for compliance; LangSmith for dev |
| Guardrails | Pydantic only vs LLM judge vs rule engine | Pydantic + rule-based for deterministic checks |

---

## Next Steps

- [ ] Define agent roles and responsibilities for your primary use case
- [ ] Choose topology (start with supervisor/worker, evolve to hierarchical)
- [ ] Build shared semantic memory (vector KB of policies/regulations)
- [ ] Implement audit logging to CloudWatch with structured JSON
- [ ] Add Pydantic output validators + circuit breakers to all agents

---

**Next topic:** [04_AWS_Bedrock.md](04_AWS_Bedrock.md)
