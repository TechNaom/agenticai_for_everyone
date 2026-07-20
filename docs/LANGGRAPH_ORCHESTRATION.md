# LangGraph Orchestration

This project uses LangGraph as the workflow engine for the agentic peer-review layer.

## Head Agent

The head agent is `PeerReviewOrchestrator`.

It owns the graph and controls the state transition between specialist nodes:

```mermaid
flowchart LR
    start(["User Request"]) --> planner["Planner Agent<br/>Build plan and validate input"]
    planner -->|"valid request"| metric["Metric Analyst<br/>Fetch verified metrics"]
    planner -->|"guardrail warning"| critic["Critic Agent<br/>Validate warnings and quality"]
    metric -->|"metrics available"| compare["Peer Comparison<br/>Rank banks and create findings"]
    metric -->|"missing records"| critic
    compare --> critic
    critic --> writer["Report Writer<br/>Final source-backed output"]
    writer --> done(["Final Response"])
```

If the planner or metric analyst detects validation warnings, the graph routes directly to:

```text
critic -> report_writer
```

## Why LangGraph

LangGraph gives the project:

- explicit nodes for each agent role
- shared state across the workflow
- conditional routing
- retry/loop support later
- traceability through `node_trace`
- a clean place to add human-in-the-loop review later

## Current Nodes

| Node | Responsibility |
| --- | --- |
| `planner` | Builds the research plan and validates the request. |
| `metric_analyst` | Pulls deterministic metric comparisons from Python services. |
| `peer_comparison` | Creates findings from ranked metric outputs. |
| `critic` | Checks whether results/findings are valid enough to publish. |
| `report_writer` | Produces the final source-backed report. |

## Architecture Rule

LangGraph orchestrates the workflow. It does not own the financial truth.

```text
LangGraph nodes
  -> Python services
      -> metric store / database / filings
```

This keeps the system explainable and testable:

- Python services calculate and retrieve facts.
- LangGraph controls agent flow.
- LLM prompts can be added inside selected nodes later.

## Current Test Command

```powershell
.\.venv-test\Scripts\python -m pytest tests/test_bank_registry.py tests/test_comparison_service.py tests/test_peer_review_orchestrator.py tests/test_api.py -q
```
