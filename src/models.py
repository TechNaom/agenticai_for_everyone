"""Shared domain models for bank peer review."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, TypedDict


PeriodType = Literal["quarterly", "half_yearly", "yearly"]
OrchestrationMode = Literal["code", "prompt"]


@dataclass(frozen=True)
class MetricRecord:
    ticker: str
    metric: str
    value: float
    unit: str
    fiscal_year: int
    period: str
    period_type: PeriodType
    source: str


@dataclass(frozen=True)
class MetricComparisonRow:
    ticker: str
    metric: str
    value: float
    unit: str
    rank: int
    delta_from_best: float
    source: str


@dataclass(frozen=True)
class MetricComparison:
    metric: str
    unit: str
    rows: list[MetricComparisonRow]


@dataclass
class PeerReviewState:
    user_query: str
    banks: list[str]
    fiscal_year: int
    period: str
    period_type: PeriodType
    metrics: list[str]
    orchestration_mode: OrchestrationMode = "code"
    research_plan: dict = field(default_factory=dict)
    metric_results: list[MetricComparison] = field(default_factory=list)
    findings: list[str] = field(default_factory=list)
    validation_warnings: list[str] = field(default_factory=list)
    final_report: str = ""
    node_trace: list[str] = field(default_factory=list)
    prompt_trace: list[dict] = field(default_factory=list)
    step_logs: list[dict] = field(default_factory=list)


class PeerReviewGraphState(TypedDict):
    user_query: str
    banks: list[str]
    fiscal_year: int
    period: str
    period_type: PeriodType
    metrics: list[str]
    orchestration_mode: OrchestrationMode
    research_plan: dict
    metric_results: list[MetricComparison]
    findings: list[str]
    validation_warnings: list[str]
    final_report: str
    next_node: str
    node_trace: list[str]
    prompt_trace: list[dict]
    step_logs: list[dict]
