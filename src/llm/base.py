"""LLM client interface used by prompt-based agents."""

from __future__ import annotations

from typing import Protocol


class LLMClient(Protocol):
    def complete(self, *, agent_name: str, prompt: str, context: dict) -> str:
        """Return a model response for a specialist agent prompt."""
