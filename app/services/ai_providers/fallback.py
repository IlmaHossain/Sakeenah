"""Tries the AI providers in order, falling through on any provider failure.

Failures that fall through: rate limits (429), quota/auth problems, 5xx, timeouts and
unparseable answers (all surface as AiProviderError). Which provider served each request
(or failed) is logged. If every provider fails, the last error is raised so the route can
return a clear 503 instead of a silent empty result.
"""
import logging

from app.core.config import Settings
from app.services.ai_providers.base import AiProvider, AiProviderError
from app.services.ai_providers.gemini_provider import GeminiProvider
from app.services.ai_providers.groq_provider import GroqProvider
from app.services.ai_providers.keyword_provider import KeywordProvider
from app.services.ai_providers.openrouter_provider import OpenRouterProvider

logger = logging.getLogger(__name__)


class FallbackClassifier(AiProvider):
    name = "fallback"

    def __init__(self, providers: list[AiProvider]):
        self.providers = providers

    async def classify_feeling(self, text: str, taxonomy: list[str]) -> str:
        last_error: AiProviderError | None = None
        for provider in self.providers:
            try:
                label = await provider.classify_feeling(text, taxonomy)
            except AiProviderError as exc:
                logger.warning("AI provider %s failed: %s", provider.name, exc)
                last_error = exc
                continue
            logger.info("AI provider %s served the request -> %s", provider.name, label)
            return label
        raise last_error or AiProviderError("no AI providers configured")


def build_classifier(settings: Settings) -> FallbackClassifier:
    """Groq -> Gemini -> OpenRouter (each only if its key is set) -> keyword matching."""
    providers: list[AiProvider] = []
    if settings.groq_api_key:
        providers.append(GroqProvider(settings.groq_api_key, settings.groq_model))
    if settings.gemini_api_key:
        providers.append(GeminiProvider(settings.gemini_api_key, settings.gemini_model))
    if settings.openrouter_api_key:
        providers.append(OpenRouterProvider(settings.openrouter_api_key, settings.openrouter_model))
    providers.append(KeywordProvider())
    return FallbackClassifier(providers)
