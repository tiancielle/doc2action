"""Deterministic export of validated actions (after human approval).

Ported from LifeOS (legacy/lifeos/pipeline.py, author: Malak). Behaviour unchanged.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from app.services.actions.schema import REF_TZ, Action


def to_ics(actions: list[Action]) -> str:
    """iCalendar with one VEVENT per dated action and a reminder (VALARM) one day before.

    Timed actions last 1 hour in REF_TZ; date-only actions are all-day events.
    """
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//ActionFlow//EN", "CALSCALE:GREGORIAN"]
    for a in actions:
        if not a.due:
            continue
        uid = hashlib.sha1(f"{a.title}{a.due}".encode()).hexdigest()[:16] + "@actionflow"
        has_time = a.due.hour or a.due.minute
        start = a.due.strftime("%Y%m%dT%H%M%S") if has_time else a.due.strftime("%Y%m%d")
        end = ((a.due + timedelta(hours=1)).strftime("%Y%m%dT%H%M%S") if has_time
               else (a.due + timedelta(days=1)).strftime("%Y%m%d"))
        dt = ";VALUE=DATE" if not has_time else f";TZID={REF_TZ}"
        summary = (f"[{a.course}] " if a.course else "") + a.title
        lines += ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",
                  f"DTSTART{dt}:{start}", f"DTEND{dt}:{end}", f"SUMMARY:{summary}",
                  f"DESCRIPTION:Source: {a.source}\\nEvidence: {a.evidence}",
                  "BEGIN:VALARM", "TRIGGER:-P1D", "ACTION:DISPLAY", "DESCRIPTION:Reminder", "END:VALARM",
                  "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines)


def to_markdown(actions: list[Action]) -> str:
    """Markdown table (debug / CLI output)."""
    rows = ["| Priority | Due | Course | Action | Source |", "|---|---|---|---|---|"]
    for a in actions:
        rows.append(f"| {a.priority} | {a.due:%Y-%m-%d %H:%M}" if a.due else f"| {a.priority} | - ")
        rows[-1] += f" | {a.course or '-'} | {a.title} | {a.source} |"
    return "\n".join(rows)
