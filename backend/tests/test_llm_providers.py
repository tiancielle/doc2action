from unittest.mock import MagicMock, patch

import httpx
import pytest

from app.config import settings
from app.services.gemini_classifier import ClassificationRequest, DocumentClassifier
from app.services.llm_providers import (
    GeminiProvider, LLMProvider, OpenAICompatibleProvider, get_llm_provider, is_retryable,
)

VALID_JSON = '''{"suggested_title": "TP Spark", "document_type": "TP", "suggested_module_id": 5,
"suggested_module_name": "Big Data", "description": "RDD", "topics": ["spark"], "confidence": 0.9,
"reasoning": "ok", "requires_review": false}'''

REQUEST = ClassificationRequest(
    document_text="TP Spark RDD",
    modules=[{"id": 5, "name": "Big Data", "code": "BD501", "description": None}],
    allowed_document_types=["cours", "TD", "TP", "projet", "examen_blanc", "autre"],
)


class FakeProvider(LLMProvider):
    name = "fake"
    model = "fake-model"

    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def is_enabled(self):
        return True

    def generate_json(self, system_prompt, user_prompt, temperature, json_schema=None, model=None):
        self.calls += 1
        assert "suggested_title" in system_prompt and json_schema is not None
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class StatusError(Exception):
    def __init__(self, code):
        super().__init__(f"HTTP {code}")
        self.code = code


@pytest.fixture(autouse=True)
def no_backoff(monkeypatch):
    monkeypatch.setattr(settings, "llm_retry_backoff_seconds", 0)
    monkeypatch.setattr(settings, "gemini_max_retries", 3)


def test_factory_default_is_gemini(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    assert isinstance(get_llm_provider(), GeminiProvider)


def test_factory_openai_compatible(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai_compatible")
    assert isinstance(get_llm_provider(), OpenAICompatibleProvider)


def test_factory_unknown_provider():
    with pytest.raises(ValueError):
        get_llm_provider("does-not-exist")


def test_retries_transient_error_then_succeeds():
    provider = FakeProvider([StatusError(503), VALID_JSON])
    result = DocumentClassifier(provider).classify(REQUEST)
    assert result is not None and result.suggested_module_id == 5
    assert provider.calls == 2


def test_auth_error_is_not_retried():
    provider = FakeProvider([StatusError(401), VALID_JSON])
    clf = DocumentClassifier(provider)
    assert clf.classify(REQUEST) is None
    assert provider.calls == 1
    assert "401" in clf.last_error


def test_gives_up_after_max_retries():
    provider = FakeProvider([StatusError(503)] * 3)
    clf = DocumentClassifier(provider)
    assert clf.classify(REQUEST) is None
    assert provider.calls == 3
    assert "503" in clf.last_error


def test_is_retryable_classification():
    assert is_retryable(StatusError(429))
    assert is_retryable(httpx.ReadTimeout("timeout"))
    assert not is_retryable(StatusError(400))
    assert not is_retryable(StatusError(403))


def test_openai_compatible_provider_parses_response(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "sk-test")
    monkeypatch.setattr(settings, "openai_model", "test-model")
    monkeypatch.setattr(settings, "openai_base_url", "https://example.invalid/v1/")
    fake = MagicMock()
    fake.json.return_value = {"choices": [{"message": {"content": VALID_JSON}}]}
    with patch("app.services.llm_providers.httpx.post", return_value=fake) as post:
        result = DocumentClassifier(OpenAICompatibleProvider()).classify(REQUEST)
    assert result is not None and result.document_type == "TP"
    assert post.call_args.args[0] == "https://example.invalid/v1/chat/completions"
    assert post.call_args.kwargs["headers"]["Authorization"] == "Bearer sk-test"


def test_disabled_provider_sets_last_error(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "")
    clf = DocumentClassifier(OpenAICompatibleProvider())
    assert clf.classify(REQUEST) is None
    assert "not configured" in clf.last_error


class MultiModelProvider(FakeProvider):
    """Fake provider whose outcome depends on the model requested."""
    model = "main-model"
    fallback_models = ["backup-1", "backup-2"]

    def __init__(self, per_model):
        self.per_model = {k: list(v) for k, v in per_model.items()}
        self.calls_by_model = []

    def generate_json(self, system_prompt, user_prompt, temperature, json_schema=None, model=None):
        self.calls_by_model.append(model)
        outcome = self.per_model[model].pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def test_overload_switches_to_fallback_model():
    provider = MultiModelProvider({"main-model": [StatusError(503)], "backup-1": [VALID_JSON]})
    clf = DocumentClassifier(provider)
    result = clf.classify(REQUEST)
    assert result is not None
    assert provider.calls_by_model == ["main-model", "backup-1"]  # no retry on the overloaded model
    assert clf.last_model_used == "backup-1"


def test_model_not_found_switches_to_fallback():
    provider = MultiModelProvider({"main-model": [StatusError(404)], "backup-1": [VALID_JSON]})
    assert DocumentClassifier(provider).classify(REQUEST) is not None


def test_auth_error_does_not_try_fallbacks():
    provider = MultiModelProvider({"main-model": [StatusError(401)], "backup-1": [VALID_JSON]})
    assert DocumentClassifier(provider).classify(REQUEST) is None
    assert provider.calls_by_model == ["main-model"]


def test_all_models_overloaded_fails_with_last_error():
    provider = MultiModelProvider({
        "main-model": [StatusError(503)], "backup-1": [StatusError(503)],
        "backup-2": [StatusError(503)] * 3,
    })
    clf = DocumentClassifier(provider)
    assert clf.classify(REQUEST) is None
    assert provider.calls_by_model == ["main-model", "backup-1", "backup-2", "backup-2", "backup-2"]
    assert "backup-2" in clf.last_error


def test_gemini_provider_models_list(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "gemini_model", "gemini-3.6-flash")
    monkeypatch.setattr(settings, "gemini_fallback_models", " gemini-2.5-flash, gemini-3.6-flash ,")
    assert GeminiProvider().models == ["gemini-3.6-flash", "gemini-2.5-flash"]
