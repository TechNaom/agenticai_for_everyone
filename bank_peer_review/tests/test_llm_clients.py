import pytest

from src.llm.mock_client import MockLLMClient
from src.llm.openai_compatible_client import OpenAICompatibleClient


def test_mock_llm_client_returns_agent_response():
    response = MockLLMClient().complete(
        agent_name="planner",
        prompt="test prompt",
        context={"banks": ["JPM", "BAC"]},
    )

    assert response.startswith("Plan:")


def test_openai_compatible_client_requires_api_key():
    client = OpenAICompatibleClient(api_key="", base_url="https://example.com/v1")

    with pytest.raises(RuntimeError, match="LLM_API_KEY"):
        client.complete(agent_name="planner", prompt="test", context={})
