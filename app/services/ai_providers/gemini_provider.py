"""Google Gemini provider (free tier, generateContent REST API)."""
import httpx

from app.services.ai_providers.base import (
    AiProvider,
    AiProviderError,
    build_system_prompt,
    parse_feeling,
)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class GeminiProvider(AiProvider):
    name = "gemini"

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
            "systemInstruction": {"parts": [{"text": build_system_prompt(taxonomy)}]},
            "contents": [{"role": "user", "parts": [{"text": text}]}],
            "generationConfig": {"temperature": 0, "maxOutputTokens": 50},
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
                resp = await client.post(
                    GEMINI_URL.format(model=self.model),
                    json=payload,
                    headers={"x-goog-api-key": self.api_key},
                )
            resp.raise_for_status()
            parts = resp.json()["candidates"][0]["content"]["parts"]
            content = "".join(p.get("text", "") for p in parts)
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            raise AiProviderError(f"gemini request failed: {exc!r}") from exc
        return parse_feeling(content, taxonomy)
