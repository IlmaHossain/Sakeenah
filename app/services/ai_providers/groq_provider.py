"""Groq provider (free tier, OpenAI-compatible chat completions API)."""
import httpx

from app.services.ai_providers.base import (
    AiProvider,
    AiProviderError,
    build_system_prompt,
    parse_feeling,
)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


class GroqProvider(AiProvider):
    name = "groq"

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.transport = transport  # injectable so tests can mock HTTP

    async def classify_feeling(self, text: str, taxonomy: list[str]) -> str:
        payload = {
            "model": self.model,
            "temperature": 0,
            "max_tokens": 200,  # headroom for the model's short reasoning before the label
            "reasoning_effort": "low",
            "messages": [
                {"role": "system", "content": build_system_prompt(taxonomy)},
                {"role": "user", "content": text},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
                resp = await client.post(
                    GROQ_URL, json=payload, headers={"Authorization": f"Bearer {self.api_key}"}
                )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"] or ""
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            raise AiProviderError(f"groq request failed: {exc!r}") from exc
        return parse_feeling(content, taxonomy)
