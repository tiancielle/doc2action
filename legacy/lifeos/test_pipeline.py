"""Tests run WITHOUT any API key: the LLM is replaced by a mock, so we test the deterministic guardrails."""
from datetime import date
import pipeline as P

TODAY = date(2026, 10, 31)  # Saturday

def mock_llm(source, today):
    return P.RawExtraction(actions=[
        P.RawAction(title="Submit TP7 answer document", course="TALN", kind="deadline",
                    deadline_iso="2026-11-06T23:59", evidence="à rendre avant vendredi 6 novembre 2026 à 23h59", confidence=0.95),
        P.RawAction(title="Submit TP7 answer document", course="TALN", kind="deadline",   # duplicate
                    deadline_iso="2026-11-06T23:59", evidence="à rendre avant vendredi 6 novembre 2026 à 23h59", confidence=0.9),
        P.RawAction(title="PFA group meeting", kind="meeting", deadline_text="lundi prochain à 14h",
                    evidence="réunion du groupe PFA lundi prochain à 14h", confidence=0.8),
        P.RawAction(title="Book the dentist", kind="task", deadline_iso="2026-11-10",           # hallucination
                    evidence="rendez-vous chez le dentiste", confidence=0.9),
        P.RawAction(title="Old thing", kind="deadline", deadline_iso="2026-10-01",
                    evidence="à rendre avant vendredi 6 novembre 2026 à 23h59", confidence=0.9),
    ])

def run_mock():
    return P.run(["samples/whatsapp_groupe.txt"], today=TODAY, llm=mock_llm)

def test_dedup():
    assert sum(a.title == "Submit TP7 answer document" for a in run_mock()) == 1

def test_hallucinated_evidence_is_flagged():
    a = next(a for a in run_mock() if a.title == "Book the dentist")
    assert "evidence_not_in_source" in a.flags and P.needs_review(a)

def test_relative_date_resolved_and_flagged():
    a = next(a for a in run_mock() if a.title == "PFA group meeting")
    assert a.due.date() == date(2026, 11, 2) and a.due.hour == 14 and "relative_date_resolved" in a.flags

def test_priority_is_deterministic():
    acts = {a.title: a for a in run_mock()}
    assert acts["Submit TP7 answer document"].priority == "soon"
    assert acts["Old thing"].priority == "overdue" and "date_in_past" in acts["Old thing"].flags

def test_llm_failure_does_not_crash():
    def boom(s, t): raise RuntimeError("API down")
    out = P.run(["samples/whatsapp_groupe.txt"], today=TODAY, llm=boom)
    assert out[0].flags == ["llm_error"]

def test_ics_only_contains_dated_actions():
    ics = P.to_ics(run_mock())
    assert ics.count("BEGIN:VEVENT") == 4 and "TZID=Africa/Casablanca" in ics
