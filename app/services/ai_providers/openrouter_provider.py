"""OpenRouter provider (':free' models; OpenAI-compatible chat completions API).

Free models on OpenRouter come and go and are often rate-limited upstream, which is why
this is the last real provider in the chain. The model is configurable.
"""
import httpx

from app.services.ai_providers.base import (
    AiProvider,
    AiProviderError,
    build_system_prompt,
    parse_feeling,
)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class OpenRouterProvider(AiProvider):
    name = "openrouter"

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout: float = 20.0,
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
            "max_tokens": 200,  # headroom in case the free model "thinks" first
            "messages": [
                {"role": "system", "content": build_system_prompt(taxonomy)},
                {"role": "user", "content": text},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
                resp = await client.post(
                    OPENROUTER_URL,
                    json=payload,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"] or ""
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            raise AiProviderError(f"openrouter request failed: {exc!r}") from exc
        return parse_feeling(content, taxonomy)
