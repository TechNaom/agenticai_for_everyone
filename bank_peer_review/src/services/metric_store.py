"""Local metric repository used before live SEC/XBRL persistence is added."""

from __future__ import annotations

from collections import defaultdict

from src.models import MetricRecord, PeriodType


SAMPLE_METRICS: tuple[MetricRecord, ...] = (
    MetricRecord("JPM", "net_income", 14300, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:JPM:2026:Q1"),
    MetricRecord("BAC", "net_income", 6700, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:BAC:2026:Q1"),
    MetricRecord("WFC", "net_income", 4900, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:WFC:2026:Q1"),
    MetricRecord("C", "net_income", 4200, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:C:2026:Q1"),
    MetricRecord("GS", "net_income", 3900, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:GS:2026:Q1"),
    MetricRecord("JPM", "total_assets", 4250000, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:JPM:2026:Q1"),
    MetricRecord("BAC", "total_assets", 3270000, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:BAC:2026:Q1"),
    MetricRecord("WFC", "total_assets", 1930000, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:WFC:2026:Q1"),
    MetricRecord("C", "total_assets", 2440000, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:C:2026:Q1"),
    MetricRecord("GS", "total_assets", 1760000, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:GS:2026:Q1"),
    MetricRecord("JPM", "total_deposits", 2400000, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:JPM:2026:Q1"),
    MetricRecord("BAC", "total_deposits", 1950000, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:BAC:2026:Q1"),
    MetricRecord("WFC", "total_deposits", 1340000, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:WFC:2026:Q1"),
    MetricRecord("C", "total_deposits", 1300000, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:C:2026:Q1"),
    MetricRecord("GS", "total_deposits", 450000, "USD_M", 2026, "Q1", "quarterly", "sample:sec-xbrl:GS:2026:Q1"),
    MetricRecord("JPM", "net_income", 28000, "USD_M", 2026, "H1", "half_yearly", "sample:derived:JPM:2026:H1"),
    MetricRecord("BAC", "net_income", 13200, "USD_M", 2026, "H1", "half_yearly", "sample:derived:BAC:2026:H1"),
    MetricRecord("WFC", "net_income", 9800, "USD_M", 2026, "H1", "half_yearly", "sample:derived:WFC:2026:H1"),
    MetricRecord("C", "net_income", 8300, "USD_M", 2026, "H1", "half_yearly", "sample:derived:C:2026:H1"),
    MetricRecord("GS", "net_income", 7600, "USD_M", 2026, "H1", "half_yearly", "sample:derived:GS:2026:H1"),
    MetricRecord("JPM", "total_assets", 4310000, "USD_M", 2026, "H1", "half_yearly", "sample:sec-xbrl:JPM:2026:H1"),
    MetricRecord("BAC", "total_assets", 3310000, "USD_M", 2026, "H1", "half_yearly", "sample:sec-xbrl:BAC:2026:H1"),
    MetricRecord("WFC", "total_assets", 1950000, "USD_M", 2026, "H1", "half_yearly", "sample:sec-xbrl:WFC:2026:H1"),
    MetricRecord("C", "total_assets", 2470000, "USD_M", 2026, "H1", "half_yearly", "sample:sec-xbrl:C:2026:H1"),
    MetricRecord("GS", "total_assets", 1790000, "USD_M", 2026, "H1", "half_yearly", "sample:sec-xbrl:GS:2026:H1"),
    MetricRecord("JPM", "total_deposits", 2440000, "USD_M", 2026, "H1", "half_yearly", "sample:sec-xbrl:JPM:2026:H1"),
    MetricRecord("BAC", "total_deposits", 1980000, "USD_M", 2026, "H1", "half_yearly", "sample:sec-xbrl:BAC:2026:H1"),
    MetricRecord("WFC", "total_deposits", 1360000, "USD_M", 2026, "H1", "half_yearly", "sample:sec-xbrl:WFC:2026:H1"),
    MetricRecord("C", "total_deposits", 1320000, "USD_M", 2026, "H1", "half_yearly", "sample:sec-xbrl:C:2026:H1"),
    MetricRecord("GS", "total_deposits", 470000, "USD_M", 2026, "H1", "half_yearly", "sample:sec-xbrl:GS:2026:H1"),
    MetricRecord("JPM", "net_income", 55700, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:JPM:2025:FY"),
    MetricRecord("BAC", "net_income", 27100, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:BAC:2025:FY"),
    MetricRecord("WFC", "net_income", 19700, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:WFC:2025:FY"),
    MetricRecord("C", "net_income", 16200, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:C:2025:FY"),
    MetricRecord("GS", "net_income", 14800, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:GS:2025:FY"),
    MetricRecord("JPM", "total_assets", 4210000, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:JPM:2025:FY"),
    MetricRecord("BAC", "total_assets", 3220000, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:BAC:2025:FY"),
    MetricRecord("WFC", "total_assets", 1920000, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:WFC:2025:FY"),
    MetricRecord("C", "total_assets", 2410000, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:C:2025:FY"),
    MetricRecord("GS", "total_assets", 1720000, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:GS:2025:FY"),
    MetricRecord("JPM", "total_deposits", 2380000, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:JPM:2025:FY"),
    MetricRecord("BAC", "total_deposits", 1930000, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:BAC:2025:FY"),
    MetricRecord("WFC", "total_deposits", 1330000, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:WFC:2025:FY"),
    MetricRecord("C", "total_deposits", 1280000, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:C:2025:FY"),
    MetricRecord("GS", "total_deposits", 430000, "USD_M", 2025, "FY", "yearly", "sample:sec-xbrl:GS:2025:FY"),
)


class MetricStore:
    """Simple read model for metric records."""

    def __init__(self, records: tuple[MetricRecord, ...] = SAMPLE_METRICS) -> None:
        self._records = records

    def list_metrics(self) -> list[str]:
        return sorted({record.metric for record in self._records})

    def list_periods(self) -> list[dict]:
        seen = {
            (record.fiscal_year, record.period, record.period_type)
            for record in self._records
        }
        return [
            {"fiscal_year": year, "period": period, "period_type": period_type}
            for year, period, period_type in sorted(seen, reverse=True)
        ]

    def get_records(
        self,
        banks: list[str],
        metrics: list[str],
        fiscal_year: int,
        period: str,
        period_type: PeriodType,
    ) -> list[MetricRecord]:
        bank_set = {bank.upper() for bank in banks}
        metric_set = set(metrics)
        return [
            record
            for record in self._records
            if record.ticker in bank_set
            and record.metric in metric_set
            and record.fiscal_year == fiscal_year
            and record.period == period
            and record.period_type == period_type
        ]

    def missing_records(
        self,
        banks: list[str],
        metrics: list[str],
        fiscal_year: int,
        period: str,
        period_type: PeriodType,
    ) -> list[str]:
        records = self.get_records(banks, metrics, fiscal_year, period, period_type)
        available = defaultdict(set)
        for record in records:
            available[record.ticker].add(record.metric)

        missing = []
        for bank in banks:
            ticker = bank.upper()
            for metric in metrics:
                if metric not in available[ticker]:
                    missing.append(f"{ticker}:{metric}:{fiscal_year}:{period}")
        return missing
