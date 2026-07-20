from src.agents.peer_review_orchestrator import PeerReviewOrchestrator
from src.models import PeerReviewState


class FailingLLMClient:
    def complete(self, *, agent_name: str, prompt: str, context: dict) -> str:
        raise RuntimeError("provider down")


def test_orchestrator_generates_report_with_sources():
    state = PeerReviewState(
        user_query="Compare JPM, BAC, and WFC for Q1 2026",
        banks=["JPM", "BAC", "WFC"],
        fiscal_year=2026,
        period="Q1",
        period_type="quarterly",
        metrics=["net_income"],
    )

    result = PeerReviewOrchestrator().run(state)

    assert result.metric_results
    assert result.findings
    assert "Sources:" in result.final_report
    assert "not investment advice" in result.final_report
    assert result.node_trace == [
        "planner",
        "metric_analyst",
        "peer_comparison",
        "critic",
        "report_writer",
    ]
    assert result.step_logs
    assert any(log["event"] == "route" for log in result.step_logs)


def test_orchestrator_blocks_unsupported_metric():
    state = PeerReviewState(
        user_query="Compare unsupported metric",
        banks=["JPM", "BAC"],
        fiscal_year=2026,
        period="Q1",
        period_type="quarterly",
        metrics=["made_up_metric"],
    )

    result = PeerReviewOrchestrator().run(state)

    assert result.validation_warnings
    assert "Unsupported metrics requested" in result.validation_warnings[0]
    assert not result.metric_results
    assert result.node_trace == ["planner", "critic", "report_writer"]


def test_prompt_mode_records_prompt_trace():
    state = PeerReviewState(
        user_query="Compare JPM, BAC, and WFC for Q1 2026",
        banks=["JPM", "BAC", "WFC"],
        fiscal_year=2026,
        period="Q1",
        period_type="quarterly",
        metrics=["net_income"],
        orchestration_mode="prompt",
    )

    result = PeerReviewOrchestrator().run(state)

    assert result.prompt_trace
    assert [item["agent"] for item in result.prompt_trace] == [
        "planner",
        "metric_analyst",
        "peer_comparison",
        "critic",
        "report_writer",
    ]
    assert "Orchestration mode: prompt" in result.final_report
    assert any(log["event"] == "prompt_start" for log in result.step_logs)
    assert any(log["event"] == "prompt_end" for log in result.step_logs)


def test_planner_keeps_supported_metrics_when_some_are_invalid():
    state = PeerReviewState(
        user_query="Compare with one bad metric",
        banks=["JPM", "BAC", "WFC"],
        fiscal_year=2026,
        period="Q1",
        period_type="quarterly",
        metrics=["net_income", "made_up_metric"],
    )

    result = PeerReviewOrchestrator().run(state)

    assert result.validation_warnings
    assert any("Unsupported metrics requested" in warning for warning in result.validation_warnings)
    assert [comparison.metric for comparison in result.metric_results] == ["net_income"]
    assert result.node_trace == [
        "planner",
        "metric_analyst",
        "peer_comparison",
        "critic",
        "report_writer",
    ]


def test_prompt_failure_is_logged_and_does_not_block_code_outputs():
    state = PeerReviewState(
        user_query="Compare with hosted provider down",
        banks=["JPM", "BAC"],
        fiscal_year=2026,
        period="Q1",
        period_type="quarterly",
        metrics=["net_income"],
        orchestration_mode="prompt",
    )

    result = PeerReviewOrchestrator(llm_client=FailingLLMClient()).run(state)

    assert result.metric_results
    assert any("Prompt call failed" in warning for warning in result.validation_warnings)
    assert any(log["event"] == "prompt_error" for log in result.step_logs)
