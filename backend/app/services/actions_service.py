"""Persistance des actions renvoyées par n8n, et règles de priorité (fonctions LifeOS portées)."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Action, Resource
from app.services.actions.validation import action_key, priority_for

PRIORITE_FR = {"overdue": "en_retard", "urgent": "urgent", "soon": "bientot", "later": "plus_tard",
               "unscheduled": "sans_date"}
TYPES = {"deadline", "examen", "reunion", "tache", "info"}


def parse_echeance(value: Optional[str]) -> tuple[Optional[datetime], bool]:
    """'2026-12-12 09:00' -> (datetime, heure connue) ; '2026-12-12' -> (minuit, False) ; '' -> (None, False)."""
    value = (value or "").strip()
    if not value:
        return None, False
    for fmt, timed in (("%Y-%m-%d %H:%M", True), ("%Y-%m-%dT%H:%M", True), ("%Y-%m-%d", False)):
        try:
            return datetime.strptime(value[:16] if timed else value[:10], fmt), timed
        except ValueError:
            continue
    return None, False


def priorite(echeance: Optional[datetime], heure_connue: bool, now: Optional[datetime] = None) -> str:
    """Priorité LifeOS (en retard / urgent <= 2 j / bientôt <= 7 j / plus tard), recalculée à chaque lecture.

    En retard seulement si le jour est passé, ou si l'heure explicite est passée (même règle que n8n).
    """
    now = now or datetime.now()
    if echeance is not None and heure_connue and echeance < now:
        return "en_retard"
    return PRIORITE_FR[priority_for(echeance, now.date())]


def _bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("oui", "true", "1", "yes")


def _float(value) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def sync_actions(db: Session, resource: Resource, rows: list[dict]) -> dict:
    """Remplace les actions du document par celles reçues de n8n, de façon idempotente.

    - clé de dédoublonnage LifeOS (titre normalisé + jour) : deux envois identiques ne créent pas de doublon ;
    - une action déjà connue est mise à jour en gardant son état « fait » ;
    - les actions qui ne sont plus dans le résultat sont supprimées ; la ligne « aucune » est ignorée.
    """
    existing = {a.cle: a for a in db.query(Action).filter(Action.resource_id == resource.id).all()}
    seen: set[str] = set()
    created = updated = 0
    for row in rows:
        type_ = (row.get("type") or "").strip()
        titre = (row.get("titre") or "").strip()
        if type_ not in TYPES or not titre:
            continue
        echeance, heure_connue = parse_echeance(row.get("echeance"))
        cle = action_key(titre, echeance)
        if cle in seen:
            continue
        seen.add(cle)
        values = dict(
            module_id=resource.module_id or resource.predicted_module_id,
            type=type_, titre=titre[:255], echeance=echeance, heure_connue=heure_connue,
            priorite=priorite(echeance, heure_connue),
            citation=row.get("citation") or "", citation_verifiee=_bool(row.get("citation_verifiee")),
            confiance=_float(row.get("confiance")), flags=(row.get("flags") or "")[:255],
            statut="valide" if row.get("statut") == "valide" else "a_verifier",
        )
        action = existing.get(cle)
        if action:
            for k, v in values.items():
                setattr(action, k, v)
            updated += 1
        else:
            db.add(Action(resource_id=resource.id, cle=cle, fait=False, **values))
            created += 1
    deleted = 0
    for cle, action in existing.items():
        if cle not in seen:
            db.delete(action)
            deleted += 1
    db.commit()
    return {"created": created, "updated": updated, "deleted": deleted}


def sort_key(a: Action):
    """Par date (sans date à la fin), puis par titre."""
    return (a.echeance is None, a.echeance or datetime.max, a.titre)


def matches_filter(a: Action, filtre: Optional[str], now: datetime) -> bool:
    """Filtres de /echeances : a_venir (datée, pas faite, pas en retard), urgent (<= 2 j), a_verifier."""
    p = priorite(a.echeance, a.heure_connue, now)
    if filtre == "a_venir":
        return a.echeance is not None and not a.fait and p != "en_retard"
    if filtre == "urgent":
        return not a.fait and p == "urgent"
    if filtre == "a_verifier":
        return a.statut == "a_verifier"
    return True
