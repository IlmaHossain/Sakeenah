"""AI provider chain tests. All HTTP is mocked: no network or API keys needed."""
import httpx
import pytest

from app.core.config import Settings
from app.services.ai_providers.base import AiProvider, AiProviderError
from app.services.ai_providers.fallback import FallbackClassifier, build_classifier
from app.services.ai_providers.gemini_provider import GeminiProvider
from app.services.ai_providers.groq_provider import GroqProvider
from app.services.ai_providers.keyword_provider import KeywordProvider
from app.services.ai_providers.openrouter_provider import OpenRouterProvider
from app.services.taxonomy import FEELING_TAXONOMY as TAX


class Stub(AiProvider):
    def __init__(self, name, label=None):
        self.name, self.label, self.calls = name, label, 0

    async def classify_feeling(self, text, taxonomy):
        self.calls += 1
        if self.label is None:
            raise AiProviderError(f"{self.name} down")
        return self.label


def transport(status, body):
    return httpx.MockTransport(lambda request: httpx.Response(status, json=body))


OPENAI_OK = {"choices": [{"message": {"content": "Lonely"}}]}
GEMINI_OK = {"candidates": [{"content": {"parts": [{"text": "hopeful", "thoughtSignature": "x"}]}}]}


@pytest.mark.asyncio
async def test_falls_through_in_order_and_stops_at_first_success():
    a, b, c = Stub("a"), Stub("b", "lonely"), Stub("c", "hopeful")
    assert await FallbackClassifier([a, b, c]).classify_feeling("x", TAX) == "lonely"
    assert (a.calls, b.calls, c.calls) == (1, 1, 0)


@pytest.mark.asyncio
async def test_all_failing_raises_clear_error():
    with pytest.raises(AiProviderError):
        await FallbackClassifier([Stub("a"), Stub("b")]).classify_feeling("x", TAX)


@pytest.mark.asyncio
async def test_each_provider_parses_success():
    assert await GroqProvider("k", "m", transport=transport(200, OPENAI_OK)).classify_feeling("x", TAX) == "lonely"
    assert await OpenRouterProvider("k", "m", transport=transport(200, OPENAI_OK)).classify_feeling("x", TAX) == "lonely"
    assert await GeminiProvider("k", "m", transport=transport(200, GEMINI_OK)).classify_feeling("x", TAX) == "hopeful"


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [429, 500, 503, 401, 404])
async def test_http_errors_become_provider_errors(status):
    for provider in (
        GroqProvider("k", "m", transport=transport(status, {})),
        GeminiProvider("k", "m", transport=transport(status, {})),
        OpenRouterProvider("k", "m", transport=transport(status, {})),
    ):
        with pytest.raises(AiProviderError):
            await provider.classify_feeling("x", TAX)


@pytest.mark.asyncio
async def test_bad_model_output_is_rejected():
    for body in ({"choices": [{"message": {"content": "sadness"}}]}, {"choices": []}, {"choices": [{"message": {"content": None}}]}):
        with pytest.raises(AiProviderError):
            await GroqProvider("k", "m", transport=transport(200, body)).classify_feeling("x", TAX)


@pytest.mark.asyncio
async def test_rate_limited_groq_falls_back_to_gemini_over_http():
    chain = FallbackClassifier([
        GroqProvider("k", "m", transport=transport(429, {})),
        GeminiProvider("k", "m", transport=transport(200, GEMINI_OK)),
    ])
    assert await chain.classify_feeling("x", TAX) == "hopeful"


@pytest.mark.asyncio
async def test_keyword_last_resort():
    kw = KeywordProvider()
    assert await kw.classify_feeling("I feel so alone tonight", TAX) == "lonely"
    assert await kw.classify_feeling("thank God, I am blessed", TAX) == "grateful"
    with pytest.raises(AiProviderError):
        await kw.classify_feeling("purple bicycle", TAX)


def test_build_classifier_order_and_keyless_providers_skipped():
    s = Settings(database_url="x", firebase_service_account_key_path="x", jwt_secret="x",
                 groq_api_key="g", gemini_api_key=None, openrouter_api_key="o")
    assert [p.name for p in build_classifier(s).providers] == ["groq", "openrouter", "keyword"]
