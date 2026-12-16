"""Couche « actions » de SAHub : persistance, visibilité, état « fait » par utilisateur, planning et export.

Réutilise les fonctions de LifeOS portées dans app.services.actions (author: Malak) :
action_key (dédoublonnage), priority_for (priorité), validate/needs_review (extraction personnelle),
plan/conflicts/on_track (planificateur), to_ics (export agenda).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Iterable, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import Action, ActionState, Module, PersonalSource, Resource, ResourceStatus, User, UserRole
from app.services.actions.calendar_export import to_ics
from app.services.actions.planner import DEFAULT_EFFORT, conflicts, on_track, plan
from app.services.actions.schema import Action as LifeOSAction, RawExtraction
from app.services.actions.validation import action_key, needs_review, priority_for, validate

PRIORITE_FR = {"overdue": "en_retard", "urgent": "urgent", "soon": "bientot", "later": "plus_tard",
               "unscheduled": "sans_date"}
TYPES = {"deadline", "examen", "reunion", "tache", "info"}
KIND_TO_FR = {"deadline": "deadline", "exam": "examen", "meeting": "reunion", "task": "tache", "info": "info"}
FR_TO_KIND = {v: k for k, v in KIND_TO_FR.items()}


# ---------------------------------------------------------------- helpers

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


def default_effort(type_: str) -> int:
    """Effort LifeOS par défaut (minutes) : rendu 120, examen 240, tâche 60, réunion/info 0."""
    return DEFAULT_EFFORT.get(FR_TO_KIND.get(type_, "task"), 60)


def _bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("oui", "true", "1", "yes")


def _float(value) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _upsert(db: Session, existing: dict[str, Action], items: list[dict], base: dict) -> dict:
    """Remplace un ensemble d'actions (même document ou même source) par `items`, de façon idempotente.

    Une action déjà connue (même clé LifeOS) est mise à jour ; son état « fait » (action_states) est conservé.
    Les actions absentes du nouveau résultat sont supprimées.
    """
    seen: set[str] = set()
    created = updated = 0
    for values in items:
        cle = values.pop("cle")
        if cle in seen:
            continue
        seen.add(cle)
        action = existing.get(cle)
        if action:
            for k, v in values.items():
                setattr(action, k, v)
            updated += 1
        else:
            db.add(Action(cle=cle, **base, **values))
            created += 1
    deleted = 0
    for cle, action in existing.items():
        if cle not in seen:
            db.query(ActionState).filter(ActionState.action_id == action.id).delete()
            db.delete(action)
            deleted += 1
    db.commit()
    return {"created": created, "updated": updated, "deleted": deleted}


# ---------------------------------------------------------------- n8n -> SAHub (documents)

def sync_actions(db: Session, resource: Resource, rows: list[dict]) -> dict:
    """Actions d'un document SAHub, renvoyées par le workflow n8n (lignes du nœud de validation).

    La ligne « aucune » (aucune action détectée) est ignorée.
    """
    items = []
    for row in rows:
        type_ = (row.get("type") or "").strip()
        titre = (row.get("titre") or "").strip()
        if type_ not in TYPES or not titre:
            continue
        echeance, heure_connue = parse_echeance(row.get("echeance"))
        items.append(dict(
            cle=action_key(titre, echeance), module_id=resource.module_id or resource.predicted_module_id,
            type=type_, titre=titre[:255], echeance=echeance, heure_connue=heure_connue,
            effort_min=default_effort(type_), priorite=priorite(echeance, heure_connue),
            citation=row.get("citation") or "", citation_verifiee=_bool(row.get("citation_verifiee")),
            confiance=_float(row.get("confiance")), flags=(row.get("flags") or "")[:255],
            statut="valide" if row.get("statut") == "valide" else "a_verifier",
        ))
    existing = {a.cle: a for a in db.query(Action).filter(Action.resource_id == resource.id).all()}
    return _upsert(db, existing, items, {"resource_id": resource.id})


# ---------------------------------------------------------------- sources personnelles (LifeOS)

def _match_module(db: Session, course: Optional[str]) -> Optional[int]:
    """Relie le cours cité dans la source à un module SAHub (nom ou code, sans tenir compte de la casse)."""
    if not course:
        return None
    c = course.strip().lower()
    for m in db.query(Module).all():
        names = [m.name.lower()] + ([m.code.lower()] if m.code else [])
        if any(c == n or c in n or n in c for n in names):
            return m.id
    return None


def store_personal_actions(db: Session, source: PersonalSource, raw: RawExtraction, today: date) -> dict:
    """Validation déterministe LifeOS (validate) puis enregistrement des actions de la source.

    Dédoublonnage entre sources (LifeOS) : une action déjà connue de l'utilisateur via une autre source
    personnelle (même titre normalisé, même jour) n'est pas recréée.
    """
    validated: list[LifeOSAction] = validate(raw, source.texte, source.titre, today)
    other_keys = {cle for (cle,) in db.query(Action.cle).filter(
        Action.owner_id == source.owner_id, Action.source_id != source.id).all()}
    items, skipped = [], 0
    for a in validated:
        cle = action_key(a.title, a.due)
        if cle in other_keys:
            skipped += 1
            continue
        heure_connue = bool(a.due and (a.due.hour or a.due.minute))
        type_ = KIND_TO_FR.get(a.kind, "tache")
        items.append(dict(
            cle=cle, module_id=_match_module(db, a.course), type=type_, titre=a.title[:255],
            echeance=a.due, heure_connue=heure_connue, effort_min=default_effort(type_),
            priorite=priorite(a.due, heure_connue), citation=a.evidence,
            citation_verifiee="evidence_not_in_source" not in a.flags, confiance=a.confidence,
            flags=", ".join(a.flags)[:255], statut="a_verifier" if needs_review(a) else "valide",
        ))
    existing = {a.cle: a for a in db.query(Action).filter(Action.source_id == source.id).all()}
    result = _upsert(db, existing, items, {"source_id": source.id, "owner_id": source.owner_id})
    return {**result, "doublons_ignores": skipped}


# ---------------------------------------------------------------- visibilité et état par utilisateur

def visible_actions_query(db: Session, user: User):
    """Actions visibles par l'utilisateur : ses actions personnelles + celles des documents qu'il peut voir."""
    query = db.query(Action).outerjoin(Resource, Action.resource_id == Resource.id)
    course = Action.resource_id.isnot(None)
    if user.role == UserRole.STUDENT:  # same rule as the resources: published only
        course = course & (Resource.status == ResourceStatus.PUBLISHED)
    return query.filter(or_(course, Action.owner_id == user.id))


def done_ids(db: Session, user: User, action_ids: Iterable[int]) -> set[int]:
    ids = list(action_ids)
    if not ids:
        return set()
    return {aid for (aid,) in db.query(ActionState.action_id).filter(
        ActionState.user_id == user.id, ActionState.action_id.in_(ids), ActionState.fait.is_(True)).all()}


def set_done(db: Session, user: User, action: Action, fait: bool) -> None:
    state = db.query(ActionState).filter(ActionState.user_id == user.id, ActionState.action_id == action.id).first()
    if state:
        state.fait = fait
    else:
        db.add(ActionState(user_id=user.id, action_id=action.id, fait=fait))
    db.commit()


def sort_key(a: Action):
    """Par date (sans date à la fin), puis par titre."""
    return (a.echeance is None, a.echeance or datetime.max, a.titre)


def matches_filter(a: Action, filtre: Optional[str], fait: bool, now: datetime) -> bool:
    """Filtres de /echeances : a_venir (datée, pas faite, pas en retard), urgent (<= 2 j), a_verifier."""
    p = priorite(a.echeance, a.heure_connue, now)
    if filtre == "a_venir":
        return a.echeance is not None and not fait and p != "en_retard"
    if filtre == "urgent":
        return not fait and p == "urgent"
    if filtre == "a_verifier":
        return a.statut == "a_verifier"
    return True


# ---------------------------------------------------------------- planning et export (LifeOS)

def open_actions(db: Session, user: User) -> list[Action]:
    """Actions non faites de l'utilisateur, hors actions à vérifier : base du planning et de l'export agenda."""
    actions = [a for a in visible_actions_query(db, user).all() if a.statut == "valide"]
    done = done_ids(db, user, (a.id for a in actions))
    return sorted((a for a in actions if a.id not in done), key=sort_key)


def _row(a: Action) -> dict:
    """Ligne au format du planificateur LifeOS (id, title, kind, due, effort_min)."""
    effort = a.effort_min if a.effort_min is not None else default_effort(a.type)
    return {"id": a.id, "title": a.titre, "kind": FR_TO_KIND.get(a.type, "task"), "due": a.echeance,
            "effort_min": effort}


def planning(db: Session, user: User, now: Optional[datetime] = None) -> dict:
    """Blocs de travail de 90 min avant chaque échéance, conflits, surcharge et score « dans les temps »."""
    now = now or datetime.now()
    today = now.date()
    actions = open_actions(db, user)
    rows = [_row(a) for a in actions]
    p = plan(rows, today, now=now)
    by_id = {a.id: a for a in actions}
    upcoming = [a for a in actions if a.echeance and a.echeance.date() >= today]
    urgent = [a for a in upcoming if (a.echeance.date() - today).days <= 2]
    brief = (f"{len(upcoming)} échéance(s) à venir, dont {len(urgent)} dans les 48 h ; "
             f"{len(p['unplaced'])} ne peuvent pas être entièrement planifiée(s).")
    if upcoming:
        nxt = upcoming[0]
        brief += f" Prochaine : {nxt.titre} ({nxt.echeance:%d/%m}{nxt.echeance.strftime(' à %H:%M') if nxt.heure_connue else ''})."
    return {
        "brief": brief,
        "on_track": on_track(rows, p, today),
        "blocks": [{"action_id": b["id"], "titre": b["title"], "debut": b["start"], "fin": b["end"],
                    "echeance": by_id[b["id"]].echeance} for b in p["blocks"]],
        "unplaced": [{"action_id": u["id"], "titre": u["title"], "echeance": u["due"],
                      "blocs_manquants": u["missing_blocks"]} for u in p["unplaced"]],
        "conflicts": [{"type": c["type"], "jour": c["day"],
                       "actions": [{"action_id": r["id"], "titre": r["title"], "echeance": r["due"]} for r in c["items"]]}
                      for c in conflicts([r for r in rows if r["due"] and r["due"].date() >= today])],
    }


def calendar_ics(db: Session, user: User) -> str:
    """Export iCalendar (LifeOS to_ics) des échéances validées, datées et non faites, avec rappel la veille."""
    out = []
    for a in open_actions(db, user):
        if not a.echeance:
            continue
        source = a.resource.title if a.resource else (a.source.titre if a.source else "SAHub")
        out.append(LifeOSAction(a.titre, a.module.name if a.module else None, FR_TO_KIND.get(a.type, "task"),
                                a.echeance, a.priorite, a.confiance or 0.0, a.citation or "", source, []))
    return to_ics(out)
