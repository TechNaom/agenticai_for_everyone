"""Deterministic bank metric comparison logic."""

from __future__ import annotations

from collections import defaultdict

from src.models import MetricComparison, MetricComparisonRow, PeriodType
from src.services.metric_store import MetricStore


class ComparisonService:
    def __init__(self, metric_store: MetricStore | None = None) -> None:
        self.metric_store = metric_store or MetricStore()

    def compare(
        self,
        banks: list[str],
        metrics: list[str],
        fiscal_year: int,
        period: str,
        period_type: PeriodType,
    ) -> list[MetricComparison]:
        records = self.metric_store.get_records(
            banks=banks,
            metrics=metrics,
            fiscal_year=fiscal_year,
            period=period,
            period_type=period_type,
        )
        by_metric = defaultdict(list)
        for record in records:
            by_metric[record.metric].append(record)

        comparisons: list[MetricComparison] = []
        for metric in metrics:
            metric_records = sorted(
                by_metric.get(metric, []),
                key=lambda record: record.value,
                reverse=True,
            )
            if not metric_records:
                continue

            best_value = metric_records[0].value
            rows = [
                MetricComparisonRow(
                    ticker=record.ticker,
                    metric=record.metric,
                    value=record.value,
                    unit=record.unit,
                    rank=index + 1,
                    delta_from_best=record.value - best_value,
                    source=record.source,
                )
                for index, record in enumerate(metric_records)
            ]
            comparisons.append(
                MetricComparison(
                    metric=metric,
                    unit=metric_records[0].unit,
                    rows=rows,
                )
            )
        return comparisons

    def missing_inputs(
        self,
        banks: list[str],
        metrics: list[str],
        fiscal_year: int,
        period: str,
        period_type: PeriodType,
    ) -> list[str]:
        return self.metric_store.missing_records(
            banks=banks,
            metrics=metrics,
            fiscal_year=fiscal_year,
            period=period,
            period_type=period_type,
        )
