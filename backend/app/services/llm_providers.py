"""
Interchangeable LLM providers.

Select the provider with the LLM_PROVIDER environment variable:
  - "gemini" (default)       -> Google Gemini via the google-genai SDK
  - "openai_compatible"      -> any OpenAI-compatible /chat/completions API
                                (OpenAI, Mistral, Groq, OpenRouter, Ollama, ...)

Every provider exposes the same tiny interface: is_enabled() and generate_json().
"""
from abc import ABC, abstractmethod
from typing import List, Optional
import logging

import httpx
from google import genai
from google.genai import types

from app.config import settings

logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    """Minimal interface every LLM provider must implement."""

    name: str = "base"
    model: str = ""
    fallback_models: List[str] = []

    @property
    def models(self) -> List[str]:
        """Main model first, then fallbacks (duplicates removed, order kept)."""
        return list(dict.fromkeys([m for m in [self.model, *self.fallback_models] if m]))

    @abstractmethod
    def is_enabled(self) -> bool:
        """True when the provider is configured (API key present, client created)."""

    @abstractmethod
    def generate_json(self, system_prompt: str, user_prompt: str, temperature: float,
                      json_schema: Optional[dict] = None, model: Optional[str] = None) -> str:
        """Send the prompts and return the raw JSON text produced by the model.

        json_schema: optional JSON schema the output must follow (used for structured output when supported).
        model: model to use for this call (defaults to self.model).

        Raises the provider's own exception on failure (the caller handles retries).
        """


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self):
        self.api_key = settings.gemini_api_key
        self.model = settings.gemini_model
        self.fallback_models = [m.strip() for m in settings.gemini_fallback_models.split(",") if m.strip()]
        self.client = None
        if self.api_key:
            try:
                self.client = genai.Client(
                    api_key=self.api_key,
                    http_options=types.HttpOptions(
                        # v1beta: system_instruction / JSON schema are supported by every model there
                        # (on v1, gemini-2.5-* rejects system_instruction with 400 INVALID_ARGUMENT)
                        api_version="v1beta",
                        timeout=int(settings.llm_timeout_seconds * 1000),
                        # Disable the SDK's hidden retries: DocumentClassifier handles retries/fallback itself
                        retry_options=types.HttpRetryOptions(attempts=1),
                    ),
                )
                logger.info(f"Gemini client initialized with models: {self.models}")
            except Exception as e:
                logger.error(f"Failed to initialize Gemini client: {e}")
                self.client = None
        else:
            logger.warning("GEMINI_API_KEY not configured, classification will be disabled")

    def is_enabled(self) -> bool:
        return self.client is not None and bool(self.api_key)

    def generate_json(self, system_prompt: str, user_prompt: str, temperature: float,
                      json_schema: Optional[dict] = None, model: Optional[str] = None) -> str:
        response = self.client.models.generate_content(
            model=model or self.model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=temperature,
                response_mime_type="application/json",
                response_json_schema=json_schema,
            ),
        )
        return response.text


class OpenAICompatibleProvider(LLMProvider):
    name = "openai_compatible"

    def __init__(self):
        self.api_key = settings.openai_api_key
        self.model = settings.openai_model
        self.base_url = settings.openai_base_url.rstrip("/")
        if not self.api_key or not self.model:
            logger.warning("OPENAI_API_KEY or OPENAI_MODEL not configured, classification will be disabled")
        else:
            logger.info(f"OpenAI-compatible provider initialized: {self.base_url} model={self.model}")

    def is_enabled(self) -> bool:
        return bool(self.api_key) and bool(self.model)

    def generate_json(self, system_prompt: str, user_prompt: str, temperature: float,
                      json_schema: Optional[dict] = None, model: Optional[str] = None) -> str:
        # The schema is already embedded in the system prompt; json_object mode is the most widely supported
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": model or self.model,
                "temperature": temperature,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
            timeout=settings.llm_timeout_seconds,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


PROVIDERS = {
    GeminiProvider.name: GeminiProvider,
    OpenAICompatibleProvider.name: OpenAICompatibleProvider,
}


def get_llm_provider(name: Optional[str] = None) -> LLMProvider:
    """Build the provider named by `name` or by settings.llm_provider."""
    key = (name or settings.llm_provider or "gemini").strip().lower()
    if key not in PROVIDERS:
        raise ValueError(f"Unknown LLM_PROVIDER '{key}'. Valid values: {', '.join(PROVIDERS)}")
    return PROVIDERS[key]()


def error_status_code(error: Exception) -> Optional[int]:
    """Extract an HTTP status code from a google-genai or httpx error, if any."""
    code = getattr(error, "code", None)
    if isinstance(code, int):
        return code
    response = getattr(error, "response", None)
    status = getattr(response, "status_code", None)
    return status if isinstance(status, int) else None


RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}
# Model-side overload/outage: switching to another model is better than retrying the same one
OVERLOAD_STATUS = {429, 500, 503, 504}


def is_overload(error: Exception) -> bool:
    return isinstance(error, httpx.TimeoutException) or error_status_code(error) in OVERLOAD_STATUS


def is_retryable(error: Exception) -> bool:
    """Transient errors (overload, rate limit, timeout) are worth retrying; auth/format errors are not."""
    if isinstance(error, (httpx.TimeoutException, httpx.TransportError)):
        return True
    status = error_status_code(error)
    if status is None:
        # e.g. invalid JSON from the model: a new attempt may succeed
        return True
    return status in RETRYABLE_STATUS
