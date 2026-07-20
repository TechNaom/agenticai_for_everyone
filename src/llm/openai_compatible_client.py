"""OpenAI-compatible hosted LLM client for prompt-mode agents."""

from __future__ import annotations

import httpx

from src.config import settings


class OpenAICompatibleClient:
    """Calls providers that implement the OpenAI chat completions API."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: int | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.llm_api_key
        self.base_url = (base_url or settings.llm_base_url).rstrip("/")
        self.model = model or settings.llm_model
        self.timeout_seconds = timeout_seconds or settings.llm_timeout_seconds

    def complete(self, *, agent_name: str, prompt: str, context: dict) -> str:
        if not self.api_key:
            raise RuntimeError(
                "LLM_API_KEY is required when LLM_PROVIDER=openai_compatible."
            )

        payload = {
            "model": self.model,
            "temperature": 0.2,
            "messages": [
                {
                    "role": "system",
                    "content": prompt,
                },
                {
                    "role": "user",
                    "content": (
                        "Run this agent step using the provided context. "
                        "Return concise, factual output only.\n\n"
                        f"Agent: {agent_name}\n"
                        f"Context: {context}"
                    ),
                },
            ],
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers=headers,
            json=payload,
            timeout=self.timeout_seconds,
        )
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(
                "Hosted LLM request failed "
                f"({response.status_code}) for model '{self.model}' at '{self.base_url}'. "
                f"Provider response: {response.text}"
            ) from exc
        data = response.json()
        return data["choices"][0]["message"]["content"].strip()
