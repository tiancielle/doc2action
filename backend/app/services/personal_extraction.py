"""Extraction des actions d'une source personnelle (pipeline LifeOS de Malak, porté dans SAHub).

Règle de conception LifeOS : le LLM ne fait que ce qui demande de comprendre la langue (l'extraction) ;
tout le reste (dates, priorité, citation, doublons) est du code déterministe (app.services.actions).
"""
from __future__ import annotations

import logging
import time
from datetime import date
from typing import Optional

from app.config import settings
from app.services.actions.schema import REF_TZ, RawExtraction
from app.services.llm_providers import LLMProvider, error_status_code, get_llm_provider, is_overload, is_retryable

logger = logging.getLogger(__name__)

WEEKDAYS_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]

# LifeOS system prompt (legacy/lifeos/pipeline.py), with French titles for the SAHub interface
SYSTEM_PROMPT = """You are an extraction engine for a student's personal assistant.
Today's date is {today} ({weekday}), timezone {tz}. Inputs may be in French, English or Darija mixed.
Extract ONLY actions that are explicitly present in the source: deadlines, exams, meetings, things to submit/prepare.
Rules:
1. Never invent a date. If the date is explicit, fill deadline_iso (YYYY-MM-DD or YYYY-MM-DDTHH:MM). If relative ("vendredi prochain", "demain 14h"), copy it to deadline_text and leave deadline_iso null. If absent, leave both null.
2. 'evidence' must be a verbatim quote (<= 25 words) from the source.
3. 'title' must be a short imperative title IN FRENCH (e.g. "Rendre le TP7", "Réviser l'examen de Vision").
4. 'course' is the course/module name if stated, else null.
5. Ignore chit-chat. If nothing actionable, return an empty list.
6. Output must follow the JSON schema, nothing else."""

# Inline JSON schema (no $ref) accepted by Gemini structured output; mirrors RawExtraction
EXTRACTION_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "actions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "course": {"type": ["string", "null"]},
                    "kind": {"type": "string", "enum": ["deadline", "exam", "meeting", "task", "info"]},
                    "deadline_iso": {"type": ["string", "null"]},
                    "deadline_text": {"type": ["string", "null"]},
                    "evidence": {"type": "string"},
                    "confidence": {"type": "number"},
                },
                "required": ["title", "kind", "evidence", "confidence"],
            },
        }
    },
    "required": ["actions"],
}


class ExtractionError(Exception):
    """Every model/attempt failed; the message is shown to the user (source in « erreur », retry possible)."""


_provider: Optional[LLMProvider] = None


def get_provider() -> LLMProvider:
    global _provider
    if _provider is None:
        _provider = get_llm_provider()
    return _provider


def extract(text: str, today: date, provider: Optional[LLMProvider] = None) -> RawExtraction:
    """One structured LLM call (with model fallback and retries, same policy as the classifier)."""
    provider = provider or get_provider()
    if not provider.is_enabled():
        raise ExtractionError(f"Fournisseur LLM « {provider.name} » non configuré (clé API manquante)")
    system = SYSTEM_PROMPT.format(today=today.isoformat(), weekday=WEEKDAYS_FR[today.weekday()], tz=REF_TZ)
    user = "--- SOURCE ---\n" + text[: settings.ai_max_document_chars]
    last_error = "aucun modèle disponible"
    models = provider.models
    for index, model in enumerate(models):
        has_next = index < len(models) - 1
        for attempt in range(max(1, settings.gemini_max_retries)):
            try:
                started = time.monotonic()
                raw = provider.generate_json(system, user, 0.0, json_schema=EXTRACTION_JSON_SCHEMA, model=model)
                result = RawExtraction.model_validate_json(raw)
                logger.info(f"Extraction LifeOS ({model}) : {len(result.actions)} action(s) en "
                            f"{time.monotonic() - started:.1f}s")
                return result
            except Exception as e:
                status = error_status_code(e)
                last_error = f"[{model}] {type(e).__name__}: {str(e)[:200]}"
                logger.warning(f"Extraction LifeOS échouée (model={model}, status={status}) : {e}")
                if status in (400, 404) and has_next:
                    break
                if not is_retryable(e):
                    raise ExtractionError(last_error) from e
                if is_overload(e) and has_next:
                    break
                if attempt < settings.gemini_max_retries - 1:
                    time.sleep(settings.llm_retry_backoff_seconds * (2 ** attempt))
    raise ExtractionError(last_error)
