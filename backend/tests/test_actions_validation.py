"""Deterministic guardrails of action extraction.

Ported from LifeOS legacy/lifeos/test_pipeline.py (author: Malak), plus extra
cases for the date resolver. No API key needed: the LLM output is hard-coded.
"""
from datetime import date, datetime
from pathlib import Path

import pytest

from app.services.actions.schema import RawAction, RawExtraction
from app.services.actions.validation import (
    action_key, needs_review, normalize, parse_relative, parse_time, priority_for, resolve_date, validate,
)

TODAY = date(2026, 10, 31)  # Saturday
FIXTURES = Path(__file__).parent / "fixtures" / "lifeos"
WHATSAPP = (FIXTURES / "whatsapp_groupe.txt").read_text(encoding="utf-8")

MOCK = RawExtraction(actions=[
    RawAction(title="Submit TP7 answer document", course="TALN", kind="deadline",
              deadline_iso="2026-11-06T23:59", evidence="à rendre avant vendredi 6 novembre 2026 à 23h59", confidence=0.95),
    RawAction(title="Submit TP7 answer document", course="TALN", kind="deadline",   # duplicate
              deadline_iso="2026-11-06T23:59", evidence="à rendre avant vendredi 6 novembre 2026 à 23h59", confidence=0.9),
    RawAction(title="PFA group meeting", kind="meeting", deadline_text="lundi prochain à 14h",
              evidence="réunion du groupe PFA lundi prochain à 14h", confidence=0.8),
    RawAction(title="Book the dentist", kind="task", deadline_iso="2026-11-10",           # hallucination
              evidence="rendez-vous chez le dentiste", confidence=0.9),
    RawAction(title="Old thing", kind="deadline", deadline_iso="2026-10-01",
              evidence="à rendre avant vendredi 6 novembre 2026 à 23h59", confidence=0.9),
])


def run_mock():
    return validate(MOCK, WHATSAPP, "whatsapp_groupe.txt", TODAY)


# --- ported from LifeOS test_pipeline.py ---

def test_dedup():
    assert sum(a.title == "Submit TP7 answer document" for a in run_mock()) == 1


def test_hallucinated_evidence_is_flagged():
    a = next(a for a in run_mock() if a.title == "Book the dentist")
    assert "evidence_not_in_source" in a.flags and needs_review(a)


def test_relative_date_resolved_and_flagged():
    a = next(a for a in run_mock() if a.title == "PFA group meeting")
    assert a.due.date() == date(2026, 11, 2) and a.due.hour == 14 and "relative_date_resolved" in a.flags


def test_priority_is_deterministic():
    acts = {a.title: a for a in run_mock()}
    assert acts["Submit TP7 answer document"].priority == "soon"
    assert acts["Old thing"].priority == "overdue" and "date_in_past" in acts["Old thing"].flags


# --- additional cases ---

def test_source_traceability_and_sorting():
    acts = run_mock()
    assert all(a.source == "whatsapp_groupe.txt" for a in acts)
    assert acts[0].title == "Old thing"                       # overdue first
    assert [a.priority for a in acts] == sorted((a.priority for a in acts),
                                                key=["overdue", "urgent", "soon", "later", "unscheduled"].index)


def test_trusted_action_needs_no_review():
    a = next(a for a in run_mock() if a.title == "Submit TP7 answer document")
    assert a.flags == [] and not needs_review(a)


def test_evidence_check_skipped_without_text():
    """Images have no text: the evidence cannot be checked, so it is not flagged as hallucinated."""
    acts = validate(MOCK, None, "photo.jpg", TODAY)
    assert not any("evidence_not_in_source" in a.flags for a in acts)


def test_low_confidence_flagged():
    raw = RawExtraction(actions=[RawAction(title="Maybe", kind="task", deadline_iso="2026-11-10",
                                           evidence="x", confidence=0.4)])
    assert "low_confidence" in validate(raw, None, "s", TODAY)[0].flags


@pytest.mark.parametrize("text, expected", [
    ("demain", datetime(2026, 11, 1, 0, 0)),
    ("demain à 18h30", datetime(2026, 11, 1, 18, 30)),
    ("après-demain", datetime(2026, 11, 2, 0, 0)),
    ("vendredi 14:00", datetime(2026, 11, 6, 14, 0)),
    ("next monday 2pm", datetime(2026, 11, 2, 14, 0)),
    ("samedi", datetime(2026, 11, 7, 0, 0)),               # today is Saturday -> next week, never today
])
def test_parse_relative(text, expected):
    assert parse_relative(text, TODAY) == expected


def test_parse_time_without_hour():
    assert parse_time("la semaine prochaine") == (0, 0)


def test_resolve_date_flags():
    bad_iso = RawAction(title="t", deadline_iso="06/11/2026", evidence="e", confidence=1)
    assert resolve_date(bad_iso, TODAY) == (None, ["invalid_iso_date", "no_date"])
    nonsense = RawAction(title="t", deadline_text="quand les poules auront des dents", evidence="e", confidence=1)
    assert resolve_date(nonsense, TODAY) == (None, ["date_unparseable"])


def test_priority_thresholds():
    assert priority_for(None, TODAY) == "unscheduled"
    assert priority_for(datetime(2026, 10, 30), TODAY) == "overdue"
    assert priority_for(datetime(2026, 11, 2), TODAY) == "urgent"     # +2 days
    assert priority_for(datetime(2026, 11, 7), TODAY) == "soon"       # +7 days
    assert priority_for(datetime(2026, 11, 8), TODAY) == "later"


def test_action_key_is_wording_insensitive():
    due = datetime(2026, 11, 6, 23, 59)
    assert action_key("Submit TP7", due) == action_key("submit  TP7!", datetime(2026, 11, 6, 8, 0))
    assert action_key("Submit TP7", due) != action_key("Submit TP8", due)
    assert normalize("Rendu : TP-7 !") == "rendu tp 7"
