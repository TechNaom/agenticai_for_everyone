"""FastAPI entrypoint for the bank peer-review service."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.agents.peer_review_orchestrator import PeerReviewOrchestrator
from src.bank_registry import BANK_REGISTRY, DEFAULT_PEER_GROUP, get_peer_group
from src.models import OrchestrationMode, PeerReviewState, PeriodType
from src.services.metric_store import MetricStore


app = FastAPI(
    title="Bank Peer Review",
    version="0.1.0",
    description="Open-source multi-agent bank peer-review API over public data.",
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DASHBOARD_DIR = PROJECT_ROOT / "dashboard"
app.mount("/dashboard", StaticFiles(directory=DASHBOARD_DIR, html=True), name="dashboard")


class PeerReviewRequest(BaseModel):
    query: str = Field(default="Compare peer banks")
    orchestration_mode: OrchestrationMode = "code"
    banks: list[str] = Field(default_factory=lambda: ["JPM", "BAC", "WFC"])
    fiscal_year: int = 2026
    period: str = "Q1"
    period_type: PeriodType = "quarterly"
    metrics: list[str] = Field(default_factory=lambda: ["net_income", "total_assets", "total_deposits"])


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/dashboard")


@app.get("/banks")
def banks(peer_group: str = DEFAULT_PEER_GROUP) -> list[dict]:
    selected = get_peer_group(peer_group)
    if not selected:
        selected = list(BANK_REGISTRY.values())
    return [asdict(bank) for bank in selected]


@app.get("/metrics")
def metrics() -> list[str]:
    return MetricStore().list_metrics()


@app.get("/periods")
def periods() -> list[dict]:
    return MetricStore().list_periods()


@app.post("/peer-review")
def peer_review(request: PeerReviewRequest) -> dict:
    state = PeerReviewState(
        user_query=request.query,
        banks=[bank.upper() for bank in request.banks],
        fiscal_year=request.fiscal_year,
        period=request.period,
        period_type=request.period_type,
        metrics=request.metrics,
        orchestration_mode=request.orchestration_mode,
    )
    result = PeerReviewOrchestrator().run(state)
    return {
        "research_plan": result.research_plan,
        "metric_results": [
            {
                "metric": comparison.metric,
                "unit": comparison.unit,
                "rows": [asdict(row) for row in comparison.rows],
            }
            for comparison in result.metric_results
        ],
        "findings": result.findings,
        "validation_warnings": result.validation_warnings,
        "node_trace": result.node_trace,
        "prompt_trace": result.prompt_trace,
        "step_logs": result.step_logs,
        "final_report": result.final_report,
    }
