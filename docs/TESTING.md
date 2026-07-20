# Testing Guide

## Focused Test Suite

Use this command for the currently implemented LangGraph/API slice:

```powershell
.\.venv-test\Scripts\python -m pytest tests/test_bank_registry.py tests/test_comparison_service.py tests/test_peer_review_orchestrator.py tests/test_api.py -q
```

Expected result:

```text
9 passed
```

## What The Tests Cover

| Test file | Coverage |
| --- | --- |
| `tests/test_bank_registry.py` | Default peer group and CIK registry validation. |
| `tests/test_comparison_service.py` | Metric ranking and missing metric detection. |
| `tests/test_peer_review_orchestrator.py` | LangGraph node path and guardrail routing. |
| `tests/test_api.py` | FastAPI health and peer-review response. |

## Manual Dashboard Test

1. Start the API:

   ```powershell
   .\.venv-test\Scripts\python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
   ```

2. Open:

   ```text
   http://127.0.0.1:8000/dashboard
   ```

3. Click `Run Review`.

4. Confirm:

   - agent boxes turn active
   - execution trace shows `planner -> metric_analyst -> peer_comparison -> critic -> report_writer`
   - metric cards render ranked banks
   - final report includes sources

## Guardrail Test

In the dashboard, change metrics to:

```text
made_up_metric
```

Expected behavior:

- graph routes through `planner -> critic -> report_writer`
- validation warning says unsupported metric
- no metric cards are rendered

## Integration Tests

Some older tests hit the live SEC EDGAR API and are marked `integration`.
Run them intentionally only when network access and SEC request headers are configured:

```powershell
.\.venv-test\Scripts\python -m pytest tests -q -m integration
```
