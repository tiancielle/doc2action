"""Envoi d'un document classé vers le workflow n8n doc2action (webhook), en tâche de fond.

Non bloquant : si N8N_WEBHOOK_URL est vide ou si n8n ne répond pas, on logge un avertissement
et le document reste classé dans SAHub.
"""
from __future__ import annotations

import logging
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

TOKEN_HEADER = "X-Doc2action-Token"
CALLBACK_PATH = "/api/v1/integrations/n8n/actions"

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="n8n-webhook")


def build_payload(resource, module_name: Optional[str]) -> dict:
    """Corps envoyé au webhook : {resource_id, titre, module, texte, url} + l'URL de retour des actions."""
    return {
        "resource_id": resource.id,
        "titre": resource.title,
        "module": module_name or "",
        "texte": (resource.extracted_text or "")[: settings.ai_max_document_chars],
        "url": f"{settings.sahub_public_url.rstrip('/')}/resources/{resource.id}",
        "callback_url": f"{settings.sahub_api_url.rstrip('/')}{CALLBACK_PATH}",
    }


def send_to_n8n(payload: dict) -> bool:
    """POST synchrone vers n8n. Ne lève jamais d'exception : renvoie True si n8n a accepté le document."""
    url = settings.n8n_webhook_url.strip()
    if not url:
        logger.warning("N8N_WEBHOOK_URL vide : document %s non envoyé à n8n", payload.get("resource_id"))
        return False
    headers = {TOKEN_HEADER: settings.n8n_webhook_token} if settings.n8n_webhook_token else {}
    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=settings.n8n_timeout_seconds)
        response.raise_for_status()
    except httpx.HTTPStatusError as e:
        logger.warning("n8n a refusé le document %s : HTTP %s %s", payload.get("resource_id"),
                       e.response.status_code, e.response.text[:200])
        return False
    except httpx.HTTPError as e:
        logger.warning("n8n injoignable (%s) : document %s non envoyé (%s)", url, payload.get("resource_id"),
                       type(e).__name__)
        return False
    logger.info("Document %s envoyé à n8n (HTTP %s)", payload.get("resource_id"), response.status_code)
    return True


def notify_document_classified(resource, module_name: Optional[str]) -> Optional[Future]:
    """Planifie l'envoi en tâche de fond. Renvoie le Future (utile aux tests), ou None si l'intégration est désactivée."""
    if not settings.n8n_webhook_url.strip():
        logger.warning("N8N_WEBHOOK_URL vide : intégration n8n désactivée (document %s non envoyé)", resource.id)
        return None
    payload = build_payload(resource, module_name)  # built now: the DB session is not used in the thread
    return _executor.submit(send_to_n8n, payload)
