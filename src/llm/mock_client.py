"""Deterministic prompt client for local tests and demos."""

from __future__ import annotations


class MockLLMClient:
    def complete(self, *, agent_name: str, prompt: str, context: dict) -> str:
        if agent_name == "planner":
            return (
                "Plan: retrieve structured metrics, compare selected peers, "
                "validate guardrails, then write a source-backed report."
            )
        if agent_name == "metric_analyst":
            return "Metric approach: use only verified metric records from the metric service."
        if agent_name == "peer_comparison":
            return "Comparison approach: rank peers by metric value and explain leaders."
        if agent_name == "critic":
            return "Critic review: check missing data, unsupported claims, and advice language."
        if agent_name == "report_writer":
            return "Report style: concise public-data peer review with sources and caveats."
        return "No prompt response configured."
