"""Deterministic guardrails for financial peer-review output."""

from __future__ import annotations

from src.bank_registry import BANK_REGISTRY
from src.models import PeerReviewState
from src.services.metric_store import MetricStore


FORBIDDEN_FINANCIAL_ADVICE = (
    "buy",
    "sell",
    "hold recommendation",
    "price target",
    "guaranteed",
    "will outperform",
)


class GuardrailService:
    def __init__(self, metric_store: MetricStore | None = None) -> None:
        self.metric_store = metric_store or MetricStore()

    def validate_request(self, state: PeerReviewState) -> list[str]:
        warnings: list[str] = []
        available_metrics = set(self.metric_store.list_metrics())
        unknown_metrics = sorted(set(state.metrics) - available_metrics)
        if unknown_metrics:
            warnings.append(f"Unsupported metrics requested: {', '.join(unknown_metrics)}")

        if not state.metrics:
            warnings.append("At least one metric is required.")

        unknown_banks = sorted(set(state.banks) - set(BANK_REGISTRY))
        if unknown_banks:
            warnings.append(f"Unsupported banks requested: {', '.join(unknown_banks)}")

        if len(state.banks) < 2:
            warnings.append("Peer review requires at least two banks.")

        return warnings

    def validate_report(self, state: PeerReviewState) -> list[str]:
        warnings: list[str] = []
        report_lower = state.final_report.lower()
        for phrase in FORBIDDEN_FINANCIAL_ADVICE:
            if phrase in report_lower:
                warnings.append(f"Report contains restricted financial advice phrase: {phrase}")

        if state.metric_results and "Sources:" not in state.final_report:
            warnings.append("Report is missing source summary.")

        if not state.metric_results:
            warnings.append("Report has no metric results.")

        return warnings
