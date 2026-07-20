# User Guide

## What This Project Does

Bank Peer Review is an open-source agentic research app for comparing public bank results.

Current working slice:

- compares sample peer metrics
- runs the request through a LangGraph orchestrator
- shows each agent step in `node_trace`
- exposes a FastAPI backend
- serves a dashboard at `/dashboard`

## Run The API

From `D:\bank_peer_review`:

```powershell
.\.venv-test\Scripts\python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Open:

```text
http://127.0.0.1:8000/dashboard
```

API docs:

```text
http://127.0.0.1:8000/docs
```

Health check:

```text
http://127.0.0.1:8000/health
```

## Prompt API Mode

Default prompt mode uses `MockLLMClient`, so it does not call an external API.

To use a hosted low-cost API provider, run:

```text
D:\bank_peer_review\RUN_PROMPT_API_MODE.bat
```

The batch file asks for:

- base URL
- model
- API key

Examples:

| Provider | Base URL | Example model |
| --- | --- | --- |
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` |
| Groq | `https://api.groq.com/openai/v1` | `llama-3.1-8b-instant` |
| OpenRouter | `https://openrouter.ai/api/v1` | `openai/gpt-4o-mini` |

In the dashboard, choose `Prompt Path` to call the selected provider.

If Groq returns `404 Not Found`, the selected model may not be available for
your account. Try:

```text
llama-3.3-70b-versatile
```

Or list available Groq models:

```powershell
Invoke-RestMethod `
  -Uri https://api.groq.com/openai/v1/models `
  -Headers @{ Authorization = "Bearer $env:LLM_API_KEY" }
```

## Dashboard Flow

1. Open `/dashboard`.
2. Select pathway:
   - `Code path`: LangGraph nodes run deterministic Python services only.
   - `Prompt path`: LangGraph nodes call prompt-based agents through the mock LLM client, while Python services still validate facts.
3. Select banks, metrics, fiscal year, period, and period type.
   - Quarterly uses `2026 / Q1`.
   - Half yearly uses `2026 / H1`.
   - Yearly uses `2025 / FY`.
3. Click `Run Review`.
4. Watch the LangGraph boxes activate:
   - Planner Agent
   - Metric Analyst
   - Peer Comparison
   - Critic Agent
   - Report Writer
5. Review findings, warnings, metric cards, prompt trace, and final report.

## API Example

```powershell
Invoke-RestMethod `
  -Uri http://127.0.0.1:8000/peer-review `
  -Method Post `
  -ContentType "application/json" `
  -Body '{
    "query": "Compare JPM, BAC, and WFC for Q1 2026",
    "orchestration_mode": "prompt",
    "banks": ["JPM", "BAC", "WFC"],
    "fiscal_year": 2026,
    "period": "Q1",
    "period_type": "quarterly",
    "metrics": ["net_income", "total_assets", "total_deposits"]
  }'
```

Expected `node_trace`:

```json
[
  "planner",
  "metric_analyst",
  "peer_comparison",
  "critic",
  "report_writer"
]
```

## Current Data

The app currently uses an in-memory sample metric store in:

```text
src/services/metric_store.py
```

Next implementation step is replacing this with SQLite while keeping the same service interface.
