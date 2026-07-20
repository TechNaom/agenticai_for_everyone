"""Factory for selecting the prompt-mode LLM provider."""

from __future__ import annotations

from src.config import settings
from src.llm.base import LLMClient
from src.llm.mock_client import MockLLMClient
from src.llm.openai_compatible_client import OpenAICompatibleClient


def build_llm_client() -> LLMClient:
    provider = settings.llm_provider.lower().strip()
    if provider == "mock":
        return MockLLMClient()
    if provider == "openai_compatible":
        return OpenAICompatibleClient()
    raise ValueError(
        "Unsupported LLM_PROVIDER. Use 'mock' or 'openai_compatible'."
    )
