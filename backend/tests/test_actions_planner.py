"""Conflict detection, work planning and workload metrics.

Ported from LifeOS legacy/lifeos/test_core.py (author: Malak). The original tests
went through SQLite (save/items); here rows are built directly, since the planner
is pure. DB/inbox/retry tests are not ported (not pure functions).
"""
from datetime import date, datetime

from app.services.actions.planner import DEFAULT_EFFORT, brief, conflicts, on_track, plan
from app.services.actions.validation import action_key

TODAY = date(2026, 10, 31)  # Saturday


def row(title, due, kind="deadline", effort=None):
    """Same shape as a saved LifeOS item."""
    return {"id": action_key(title, due), "title": title, "kind": kind, "due": due,
            "effort_min": DEFAULT_EFFORT.get(kind, 60) if effort is None else effort, "status": "todo"}


# --- ported from LifeOS test_core.py ---

def test_conflict_detection():
    t = datetime(2026, 11, 9, 14, 0)
    rows = [row("Meeting A", t, "meeting"), row("Exam B", t, "exam")]
    rows += [row(f"Rendu {i}", datetime(2026, 11, 12, 23, 59 - i)) for i in range(3)]
    assert {x["type"] for x in conflicts(rows)} == {"clash", "crunch"}


def test_plan_blocks_before_deadline_and_not_on_busy_slot():
    rows = [row("Report", datetime(2026, 11, 6, 23, 59)),                 # 120 min -> 2 blocks
            row("Meeting", datetime(2026, 11, 5, 14, 0), "meeting")]      # busy 14:00-15:00 on Thu
    bl = [b for b in plan(rows, TODAY)["blocks"] if b["title"] == "Report"]
    assert len(bl) == 2 and all(b["end"] < datetime(2026, 11, 6, 23, 59) for b in bl)
    assert all(b["start"].date() < date(2026, 11, 6) and b["start"].weekday() < 5 for b in bl)
    assert not any(b["start"] == datetime(2026, 11, 5, 14, 0) for b in bl)
    assert len({b["start"] for b in bl}) == 2


def test_overload_is_detected():
    rows = [row("Giant project", datetime(2026, 11, 3, 23, 59), effort=1200)]   # due Tue; 20h = 14 blocks
    p = plan(rows, TODAY)
    assert p["unplaced"] and p["unplaced"][0]["missing_blocks"] > 0
    assert on_track(rows, p, TODAY) == 0


def test_on_track_score():
    rows = [row("Easy", datetime(2026, 11, 6, 23, 59))]
    assert on_track(rows, plan(rows, TODAY), TODAY) == 100


# --- additional cases ---

def test_info_items_never_count_as_crunch():
    day = datetime(2026, 11, 12)
    rows = [row(f"Info {i}", day, "info") for i in range(5)]
    assert conflicts(rows) == []


def test_meetings_and_past_items_are_not_planned():
    rows = [row("Meeting", datetime(2026, 11, 4, 10, 0), "meeting"),
            row("Past", datetime(2026, 10, 20, 23, 59))]
    assert plan(rows, TODAY) == {"blocks": [], "unplaced": []}


def test_blocks_never_start_before_now():
    rows = [row("Report", datetime(2026, 11, 3, 23, 59))]                   # due Tue -> only Mon is free
    now = datetime(2026, 11, 2, 12, 0)                                      # Monday noon: morning slots gone
    p = plan(rows, date(2026, 11, 2), now=now)
    assert p["blocks"] and all(b["start"] >= now for b in p["blocks"])


def test_on_track_none_when_nothing_due():
    assert on_track([], {"blocks": [], "unplaced": []}, TODAY) is None


def test_brief_summary():
    rows = [row("Hand in TD1", datetime(2026, 11, 1, 23, 59)), row("Exam", datetime(2026, 12, 12, 9, 0), "exam")]
    s = brief(rows, plan(rows, TODAY), TODAY)
    assert s.startswith("2 open items, 1 due within 48h") and "Next: Hand in TD1" in s
