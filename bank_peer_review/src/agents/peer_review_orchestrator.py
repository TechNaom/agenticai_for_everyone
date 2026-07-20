"""Agentic peer-review orchestration.

This module intentionally keeps the first implementation deterministic. The
same node boundaries can later be backed by LangGraph and LLM prompts.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path

from langgraph.graph import END, StateGraph

from src.bank_registry import BANK_REGISTRY
from src.models import PeerReviewGraphState, PeerReviewState
from src.agents.prompts import PROMPTS
from src.llm.base import LLMClient
from src.llm.factory import build_llm_client
from src.services.comparison_service import ComparisonService
from src.services.guardrails import GuardrailService


LOG_DIR = Path(__file__).resolve().parents[2] / "logs"
logger = logging.getLogger("bank_peer_review.workflow")
if not logger.handlers:
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(LOG_DIR / "workflow.log", encoding="utf-8")
    except OSError:
        handler = logging.NullHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)


class PeerReviewOrchestrator:
    """Head agent that controls the peer-review workflow."""

    def __init__(
        self,
        comparison_service: ComparisonService | None = None,
        guardrail_service: GuardrailService | None = None,
        llm_client: LLMClient | None = None,
    ) -> None:
        self.comparison_service = comparison_service or ComparisonService()
        self.guardrail_service = guardrail_service or GuardrailService()
        self.llm_client = llm_client or build_llm_client()
        self.graph = self._build_graph()

    def run(self, state: PeerReviewState) -> PeerReviewState:
        graph_state = self._to_graph_state(state)
        self._log(
            graph_state,
            node="orchestrator",
            event="workflow_start",
            message="Peer review workflow started.",
            details={
                "mode": state.orchestration_mode,
                "banks": state.banks,
                "metrics": state.metrics,
                "period": state.period,
                "period_type": state.period_type,
            },
        )
        result = self.graph.invoke(graph_state)
        self._log(
            result,
            node="orchestrator",
            event="workflow_end",
            message="Peer review workflow completed.",
            details={"node_trace": result["node_trace"]},
        )
        return self._from_graph_state(result)

    def _build_graph(self):
        graph = StateGraph(PeerReviewGraphState)
        graph.add_node("planner", self._planner_node)
        graph.add_node("metric_analyst", self._metric_analyst_node)
        graph.add_node("peer_comparison", self._peer_comparison_node)
        graph.add_node("critic", self._critic_node)
        graph.add_node("report_writer", self._report_writer_node)

        graph.set_entry_point("planner")
        graph.add_conditional_edges(
            "planner",
            self._route_after_planner,
            {
                "metric_analyst": "metric_analyst",
                "critic": "critic",
            },
        )
        graph.add_conditional_edges(
            "metric_analyst",
            self._route_after_metric_analyst,
            {
                "peer_comparison": "peer_comparison",
                "critic": "critic",
            },
        )
        graph.add_edge("peer_comparison", "critic")
        graph.add_edge("critic", "report_writer")
        graph.add_edge("report_writer", END)
        return graph.compile()

    def _planner_node(self, state: PeerReviewGraphState) -> PeerReviewGraphState:
        self._log(state, "planner", "node_start", "Planner Agent started.")
        state["node_trace"].append("planner")
        self._run_prompt_if_enabled(state, "planner")
        state["research_plan"] = {
            "intent": "peer_metric_review",
            "orchestration_mode": state["orchestration_mode"],
            "required_agents": [
                "metric_analyst",
                "peer_comparison",
                "critic",
                "report_writer",
            ],
            "requires_filing_research": False,
            "guardrails": [
                "use_structured_metrics_only",
                "show_missing_data",
                "avoid_investment_advice",
            ],
        }
        request_state = self._from_graph_state(state)
        state["validation_warnings"].extend(
            self.guardrail_service.validate_request(request_state)
        )
        self._keep_supported_inputs(state)
        self._log(
            state,
            "planner",
            "node_end",
            "Planner Agent completed.",
            {
                "warnings": state["validation_warnings"],
                "banks": state["banks"],
                "metrics": state["metrics"],
            },
        )
        return state

    def _metric_analyst_node(self, state: PeerReviewGraphState) -> PeerReviewGraphState:
        self._log(state, "metric_analyst", "node_start", "Metric Analyst started.")
        state["node_trace"].append("metric_analyst")
        self._run_prompt_if_enabled(state, "metric_analyst")
        missing = self.comparison_service.missing_inputs(
            banks=state["banks"],
            metrics=state["metrics"],
            fiscal_year=state["fiscal_year"],
            period=state["period"],
            period_type=state["period_type"],
        )
        if missing:
            state["validation_warnings"].append(
                "Missing metric records: " + ", ".join(missing)
            )
        state["metric_results"] = self.comparison_service.compare(
            banks=state["banks"],
            metrics=state["metrics"],
            fiscal_year=state["fiscal_year"],
            period=state["period"],
            period_type=state["period_type"],
        )

        if missing and state["metric_results"]:
            self._log(
                state,
                "metric_analyst",
                "node_end",
                "Metric Analyst found missing records and kept available comparisons.",
                {
                    "missing": missing,
                    "metric_count": len(state["metric_results"]),
                },
            )
            return state

        if missing:
            self._log(
                state,
                "metric_analyst",
                "node_end",
                "Metric Analyst found missing records and no comparisons were available.",
                {"missing": missing},
            )
            return state

        self._log(
            state,
            "metric_analyst",
            "node_end",
            "Metric Analyst completed metric retrieval.",
            {"metric_count": len(state["metric_results"])},
        )
        return state

    def _peer_comparison_node(self, state: PeerReviewGraphState) -> PeerReviewGraphState:
        self._log(state, "peer_comparison", "node_start", "Peer Comparison started.")
        state["node_trace"].append("peer_comparison")
        self._run_prompt_if_enabled(state, "peer_comparison")
        findings = []
        for comparison in state["metric_results"]:
            if not comparison.rows:
                continue
            leader = comparison.rows[0]
            findings.append(
                f"{leader.ticker} ranks first for {comparison.metric} "
                f"at {leader.value:,.0f} {comparison.unit}."
            )
        state["findings"] = findings
        self._log(
            state,
            "peer_comparison",
            "node_end",
            "Peer Comparison completed.",
            {"finding_count": len(findings)},
        )
        return state

    def _critic_node(self, state: PeerReviewGraphState) -> PeerReviewGraphState:
        self._log(state, "critic", "node_start", "Critic Agent started.")
        state["node_trace"].append("critic")
        self._run_prompt_if_enabled(state, "critic")
        if state["metric_results"] and not state["findings"]:
            state["validation_warnings"].append("No findings were generated from metric results.")
        self._log(
            state,
            "critic",
            "node_end",
            "Critic Agent completed validation.",
            {"warnings": state["validation_warnings"]},
        )
        return state

    def _report_writer_node(self, state: PeerReviewGraphState) -> PeerReviewGraphState:
        self._log(state, "report_writer", "node_start", "Report Writer started.")
        state["node_trace"].append("report_writer")
        self._run_prompt_if_enabled(state, "report_writer")
        lines = [
            "# Bank Peer Review",
            "",
            f"Scope: {', '.join(state['banks'])} | {state['fiscal_year']} {state['period']} ({state['period_type']})",
            f"Orchestration mode: {state['orchestration_mode']}",
            "",
        ]

        if state["validation_warnings"]:
            lines.extend(["## Validation Warnings", ""])
            lines.extend(f"- {warning}" for warning in state["validation_warnings"])
            lines.append("")

        if state["findings"]:
            lines.extend(["## Findings", ""])
            lines.extend(f"- {finding}" for finding in state["findings"])
            lines.append("")

        for comparison in state["metric_results"]:
            lines.extend([f"## {comparison.metric}", ""])
            for row in comparison.rows:
                delta = f"{row.delta_from_best:,.0f}"
                lines.append(
                    f"- #{row.rank} {row.ticker}: {row.value:,.0f} {row.unit} "
                    f"(delta from best: {delta})"
                )
            lines.append("")

        sources = sorted({
            row.source
            for comparison in state["metric_results"]
            for row in comparison.rows
        })
        if sources:
            lines.extend(["Sources:", ""])
            lines.extend(f"- {source}" for source in sources)

        lines.extend([
            "",
            "Note: This is public-data peer analysis, not investment advice.",
        ])
        state["final_report"] = "\n".join(lines).strip()
        report_state = self._from_graph_state(state)
        state["validation_warnings"].extend(
            self.guardrail_service.validate_report(report_state)
        )
        self._log(
            state,
            "report_writer",
            "node_end",
            "Report Writer completed final report.",
            {
                "report_chars": len(state["final_report"]),
                "warnings": state["validation_warnings"],
            },
        )
        return state

    def _route_after_planner(self, state: PeerReviewGraphState) -> str:
        if self._has_fatal_request_gap(state):
            self._log(
                state,
                "planner",
                "route",
                "Routing planner output to Critic Agent due to fatal request gaps.",
            )
            return "critic"
        self._log(
            state,
            "planner",
            "route",
            "Routing planner output to Metric Analyst.",
        )
        return "metric_analyst"

    def _route_after_metric_analyst(self, state: PeerReviewGraphState) -> str:
        if state["metric_results"]:
            self._log(
                state,
                "metric_analyst",
                "route",
                "Routing available metric output to Peer Comparison.",
            )
            return "peer_comparison"
        if state["validation_warnings"]:
            self._log(
                state,
                "metric_analyst",
                "route",
                "Routing metric output to Critic Agent due to warnings.",
            )
            return "critic"
        self._log(state, "metric_analyst", "route", "Routing metric output to Peer Comparison.")
        return "peer_comparison"

    def _to_graph_state(self, state: PeerReviewState) -> PeerReviewGraphState:
        return {
            "user_query": state.user_query,
            "banks": state.banks,
            "fiscal_year": state.fiscal_year,
            "period": state.period,
            "period_type": state.period_type,
            "metrics": state.metrics,
            "orchestration_mode": state.orchestration_mode,
            "research_plan": state.research_plan,
            "metric_results": state.metric_results,
            "findings": state.findings,
            "validation_warnings": state.validation_warnings,
            "final_report": state.final_report,
            "next_node": "",
            "node_trace": state.node_trace,
            "prompt_trace": state.prompt_trace,
            "step_logs": state.step_logs,
        }

    def _from_graph_state(self, state: PeerReviewGraphState) -> PeerReviewState:
        return PeerReviewState(
            user_query=state["user_query"],
            banks=state["banks"],
            fiscal_year=state["fiscal_year"],
            period=state["period"],
            period_type=state["period_type"],
            metrics=state["metrics"],
            orchestration_mode=state["orchestration_mode"],
            research_plan=state["research_plan"],
            metric_results=state["metric_results"],
            findings=state["findings"],
            validation_warnings=state["validation_warnings"],
            final_report=state["final_report"],
            node_trace=state["node_trace"],
            prompt_trace=state["prompt_trace"],
            step_logs=state["step_logs"],
        )

    def _run_prompt_if_enabled(self, state: PeerReviewGraphState, agent_name: str) -> None:
        if state["orchestration_mode"] != "prompt":
            self._log(
                state,
                agent_name,
                "prompt_skipped",
                "Prompt skipped because Code Path is selected.",
            )
            return

        prompt = PROMPTS[agent_name]
        self._log(
            state,
            agent_name,
            "prompt_start",
            "Prompt call started.",
            {"provider_mode": state["orchestration_mode"]},
        )
        try:
            response = self.llm_client.complete(
                agent_name=agent_name,
                prompt=prompt,
                context={
                    "user_query": state["user_query"],
                    "banks": state["banks"],
                    "fiscal_year": state["fiscal_year"],
                    "period": state["period"],
                    "period_type": state["period_type"],
                    "metrics": state["metrics"],
                    "validation_warnings": state["validation_warnings"],
                },
            )
        except Exception as exc:
            message = f"Prompt call failed for {agent_name}: {exc}"
            state["validation_warnings"].append(message)
            self._log(
                state,
                agent_name,
                "prompt_error",
                "Prompt call failed; continuing with deterministic services.",
                {"error": str(exc)},
            )
            return
        state["prompt_trace"].append(
            {
                "agent": agent_name,
                "prompt": prompt.strip(),
                "response": response,
            }
        )
        self._log(
            state,
            agent_name,
            "prompt_end",
            "Prompt call completed.",
            {"response_preview": response[:160]},
        )

    def _log(
        self,
        state: PeerReviewGraphState,
        node: str,
        event: str,
        message: str,
        details: dict | None = None,
    ) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "node": node,
            "event": event,
            "message": message,
            "details": details or {},
        }
        state["step_logs"].append(entry)
        logger.info(json.dumps(entry, sort_keys=True))

    def _keep_supported_inputs(self, state: PeerReviewGraphState) -> None:
        supported_banks = [bank for bank in state["banks"] if bank in BANK_REGISTRY]
        supported_metrics_set = set(self.guardrail_service.metric_store.list_metrics())
        supported_metrics = [
            metric for metric in state["metrics"] if metric in supported_metrics_set
        ]

        if supported_banks != state["banks"]:
            self._log(
                state,
                "planner",
                "input_filter",
                "Planner removed unsupported banks and kept supported banks.",
                {"before": state["banks"], "after": supported_banks},
            )
            state["banks"] = supported_banks

        if supported_metrics != state["metrics"]:
            self._log(
                state,
                "planner",
                "input_filter",
                "Planner removed unsupported metrics and kept supported metrics.",
                {"before": state["metrics"], "after": supported_metrics},
            )
            state["metrics"] = supported_metrics

    def _has_fatal_request_gap(self, state: PeerReviewGraphState) -> bool:
        return len(state["banks"]) < 2 or not state["metrics"]
