from src.services.comparison_service import ComparisonService


def test_compare_ranks_banks_by_metric_value():
    result = ComparisonService().compare(
        banks=["JPM", "BAC", "WFC"],
        metrics=["net_income"],
        fiscal_year=2026,
        period="Q1",
        period_type="quarterly",
    )

    assert len(result) == 1
    assert [row.ticker for row in result[0].rows] == ["JPM", "BAC", "WFC"]
    assert [row.rank for row in result[0].rows] == [1, 2, 3]


def test_missing_inputs_reports_bank_metric_pairs():
    missing = ComparisonService().missing_inputs(
        banks=["JPM", "BAC"],
        metrics=["net_interest_margin"],
        fiscal_year=2026,
        period="Q1",
        period_type="quarterly",
    )

    assert missing == [
        "JPM:net_interest_margin:2026:Q1",
        "BAC:net_interest_margin:2026:Q1",
    ]


def test_half_yearly_default_metrics_are_available():
    result = ComparisonService().compare(
        banks=["JPM", "BAC", "WFC"],
        metrics=["net_income", "total_assets", "total_deposits"],
        fiscal_year=2026,
        period="H1",
        period_type="half_yearly",
    )

    assert [comparison.metric for comparison in result] == [
        "net_income",
        "total_assets",
        "total_deposits",
    ]


def test_yearly_default_metrics_are_available():
    result = ComparisonService().compare(
        banks=["JPM", "BAC", "WFC"],
        metrics=["net_income", "total_assets", "total_deposits"],
        fiscal_year=2025,
        period="FY",
        period_type="yearly",
    )

    assert [comparison.metric for comparison in result] == [
        "net_income",
        "total_assets",
        "total_deposits",
    ]
