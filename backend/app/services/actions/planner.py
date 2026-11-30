"""Deterministic cross-source reasoning on saved actions: conflicts, work planning, workload metrics.

Ported from LifeOS (legacy/lifeos/core.py, author: Malak). Behaviour unchanged.

Every function works on plain "rows": dicts with at least
    id, title, kind, due (datetime | None), effort_min (int | None)
so they can be fed from the database later without coupling to the ORM.
"""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Iterator, Optional

DEFAULT_EFFORT = {"deadline": 120, "exam": 240, "task": 60, "meeting": 0, "info": 0}   # minutes, editable
SLOTS = [(9, 0), (10, 30), (14, 0), (15, 30)]                                         # 90-min work blocks
BLOCK = timedelta(minutes=90)
PLANNING_HORIZON_DAYS = 14


def conflicts(rows: list[dict]) -> list[dict]:
    """'clash' = 2+ timed items at the same minute; 'crunch' = 3+ non-info items on the same day."""
    by_day = defaultdict(list)
    by_time = defaultdict(list)
    for r in rows:
        if not r["due"]:
            continue
        by_day[r["due"].date()].append(r)
        if r["due"].hour or r["due"].minute:
            by_time[r["due"]].append(r)
    out = [{"type": "clash", "when": t, "day": t.date(), "items": v} for t, v in by_time.items() if len(v) > 1]
    out += [{"type": "crunch", "when": d, "day": d, "items": v}
            for d, v in by_day.items() if len([x for x in v if x["kind"] != "info"]) >= 3]
    return sorted(out, key=lambda x: x["day"])


def _free(day: date, busy: list[tuple[datetime, datetime]], used: set[datetime]) -> Iterator[tuple[datetime, datetime]]:
    for h, m in SLOTS:
        s = datetime(day.year, day.month, day.day, h, m)
        e = s + BLOCK
        if s in used:
            continue
        if any(s < be and bs < e for bs, be in busy):
            continue
        yield s, e


def plan(rows: list[dict], today: date, now: Optional[datetime] = None) -> dict:
    """Place work blocks BEFORE each deadline (latest day first, one block/day/task to spread the effort),
    on weekdays, avoiding timed meetings/exams. Tasks that cannot fit are reported (overload detection).

    Returns {"blocks": [{id, title, start, end}], "unplaced": [row + missing_blocks]}.
    """
    now = now or datetime.combine(today, datetime.min.time())
    busy = [(r["due"], r["due"] + timedelta(hours=1)) for r in rows
            if r["due"] and r["kind"] in ("meeting", "exam") and (r["due"].hour or r["due"].minute)]
    used: set[datetime] = set()
    blocks, unplaced = [], []
    todo = [r for r in rows if r["due"] and r["effort_min"] and r["kind"] not in ("meeting", "info")
            and r["due"].date() >= today]
    for r in sorted(todo, key=lambda r: r["due"]):
        need = math.ceil(r["effort_min"] / 90)
        placed = 0
        days = [r["due"].date() - timedelta(days=k) for k in range(1, PLANNING_HORIZON_DAYS + 1)]  # strictly before
        days = [d for d in days if d >= today and d.weekday() < 5]
        while placed < need:
            progress = False
            for d in days:                                                            # latest day first
                slot = next(((s, e) for s, e in reversed(list(_free(d, busy, used))) if s >= now), None)
                if slot:
                    used.add(slot[0])
                    blocks.append({"id": r["id"], "title": r["title"], "start": slot[0], "end": slot[1]})
                    placed += 1
                    progress = True
                    if placed == need:
                        break
            if not progress:
                break
        if placed < need:
            unplaced.append({**r, "missing_blocks": need - placed})
    return {"blocks": sorted(blocks, key=lambda b: b["start"]), "unplaced": unplaced}


def on_track(rows: list[dict], p: dict, today: date) -> Optional[int]:
    """% of the next-7-days workload that is fully scheduled (None if nothing is due)."""
    horizon = [r for r in rows if r["due"] and today <= r["due"].date() <= today + timedelta(days=7)
               and r["effort_min"] and r["kind"] not in ("meeting", "info")]
    if not horizon:
        return None
    bad = {u["id"] for u in p["unplaced"]}
    return round(100 * sum(r["id"] not in bad for r in horizon) / len(horizon))


def brief(rows: list[dict], p: dict, today: date) -> str:
    """One-line daily summary (basis for a daily digest notification)."""
    dated = [r for r in rows if r["due"]]
    urgent = [r for r in dated if (r["due"].date() - today).days <= 2]
    s = f"{len(rows)} open items, {len(urgent)} due within 48h, {len(p['unplaced'])} cannot be fully planned."
    if dated:
        s += f" Next: {dated[0]['title']} ({dated[0]['due']:%a %d %b})."
    return s
