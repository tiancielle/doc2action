"""Deterministic validation of LLM-extracted actions.

Ported from LifeOS (legacy/lifeos/pipeline.py + core.item_id, author: Malak).
Design rule kept from LifeOS: the LLM only extracts; dates, priority, dedup and
the evidence check are plain, tested code.

Changes vs the original (behaviour unchanged):
- `validate` takes `source_text` / `source_name` instead of a dict (SAHub already
  stores the extracted text on the resource).
- private helpers are public (`normalize`, `parse_time`) so they can be reused.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timedelta
from typing import Optional

from app.services.actions.schema import Action, RawAction, RawExtraction

# Flags that require a human check before an action is saved
REVIEW_FLAGS = ("evidence_not_in_source", "low_confidence", "date_unparseable",
                "invalid_iso_date", "date_in_past", "relative_date_resolved", "no_date")

PRIORITY_ORDER = {"overdue": 0, "urgent": 1, "soon": 2, "later": 3, "unscheduled": 4}

WEEKDAYS = {"lundi": 0, "mardi": 1, "mercredi": 2, "jeudi": 3, "vendredi": 4, "samedi": 5, "dimanche": 6,
            "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}


def normalize(s: str) -> str:
    """Lowercase, punctuation-insensitive form used for dedup and evidence matching."""
    return re.sub(r"\W+", " ", s.lower()).strip()


def action_key(title: str, due: Optional[datetime]) -> str:
    """Stable dedup key: same (normalized title, day) -> same action, whatever the source or wording."""
    return hashlib.sha1(f"{normalize(title)}|{due.date() if due else ''}".encode()).hexdigest()[:12]


def parse_time(txt: str) -> tuple[int, int]:
    """Extract an hour from '14h', '14h30', '14:30' or '2pm'; (0, 0) if none."""
    m = re.search(r"(\d{1,2})\s*(?:h|:)\s*(\d{2})?", txt)
    if m:
        return int(m.group(1)), int(m.group(2) or 0)
    m = re.search(r"(\d{1,2})\s*(am|pm)\b", txt)
    if m:
        return (int(m.group(1)) % 12) + (12 if m.group(2) == "pm" else 0), 0
    return 0, 0


def parse_relative(txt: str, today: date) -> Optional[datetime]:
    """FR/EN resolver: weekday names, demain/tomorrow, apres-demain. Next occurrence strictly after today."""
    t = txt.lower()
    h, mi = parse_time(t)
    base = None
    if re.search(r"apr[eè]s[- ]demain|day after tomorrow", t):
        base = today + timedelta(days=2)
    elif re.search(r"\bdemain\b|\btomorrow\b", t):
        base = today + timedelta(days=1)
    else:
        for name, idx in WEEKDAYS.items():
            if re.search(rf"\b{name}\b", t):
                delta = (idx - today.weekday()) % 7 or 7
                base = today + timedelta(days=delta)
                break
    return datetime(base.year, base.month, base.day, h, mi) if base else None


def resolve_date(a: RawAction, today: date) -> tuple[Optional[datetime], list[str]]:
    """Explicit ISO date first, then relative text (own resolver, then dateparser). Never invents a date."""
    flags: list[str] = []
    if a.deadline_iso:
        try:
            return datetime.fromisoformat(a.deadline_iso), flags
        except ValueError:
            flags.append("invalid_iso_date")
    if a.deadline_text:
        d = parse_relative(a.deadline_text, today)
        if d is None:
            import dateparser
            d = dateparser.parse(a.deadline_text, languages=["fr", "en"],
                                 settings={"RELATIVE_BASE": datetime.combine(today, datetime.min.time()),
                                           "PREFER_DATES_FROM": "future"})
        if d:
            flags.append("relative_date_resolved")
            return d, flags
        flags.append("date_unparseable")
    else:
        flags.append("no_date")
    return None, flags


def priority_for(due: Optional[datetime], today: date) -> str:
    if due is None:
        return "unscheduled"
    days = (due.date() - today).days
    return "overdue" if days < 0 else "urgent" if days <= 2 else "soon" if days <= 7 else "later"


def validate(raw: RawExtraction, source_text: Optional[str], source_name: str, today: date) -> list[Action]:
    """Resolve dates, flag suspicious actions, dedup, and sort by priority then due date.

    source_text: text the LLM saw (None/'' for images: the evidence check is then skipped).
    """
    out: list[Action] = []
    seen = set()
    src_norm = normalize(source_text) if source_text else None
    for a in raw.actions:
        due, flags = resolve_date(a, today)
        if src_norm is not None and normalize(a.evidence) not in src_norm:
            flags.append("evidence_not_in_source")      # possible hallucination -> human must check
        if a.confidence < 0.6:
            flags.append("low_confidence")
        if due and due.date() < today:
            flags.append("date_in_past")
        key = (normalize(a.title), due.date() if due else None)
        if key in seen:
            continue                                     # dedup inside one extraction
        seen.add(key)
        out.append(Action(a.title.strip(), a.course, a.kind, due, priority_for(due, today),
                          a.confidence, a.evidence, source_name, flags))
    return sorted(out, key=lambda x: (PRIORITY_ORDER[x.priority], x.due or datetime.max))


def needs_review(a: Action) -> bool:
    return any(f in a.flags for f in REVIEW_FLAGS)
