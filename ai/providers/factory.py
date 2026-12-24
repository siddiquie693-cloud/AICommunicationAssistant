
from django.conf import settings

from ai.providers.base import AIProvider
from ai.providers.gemini import GeminiProvider
from ai.providers.mock import MockAIProvider
from ai.providers.openai import OpenAIProvider


def get_ai_provider(
    provider_name: str | None = None,
) -> AIProvider:
    """
    Return the configured AI provider from Django settings.
    """
    if provider_name is None:
        provider_name = getattr(settings, "AI_PROVIDER", "mock")

    provider_name = provider_name.strip().lower()

    if provider_name == "mock":
        return MockAIProvider()

    if provider_name == "openai":
        return OpenAIProvider()

    if provider_name == "gemini":
        return GeminiProvider()

    raise ValueError(
        f"Unsupported AI provider: {provider_name}"
    )