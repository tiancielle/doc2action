"""Calendar / markdown export.

test_ics_only_contains_dated_actions is ported from LifeOS legacy/lifeos/test_pipeline.py
(author: Malak); the other cases are new.
"""
from datetime import date, datetime

from app.services.actions.calendar_export import to_ics, to_markdown
from app.services.actions.schema import Action
from app.services.actions.validation import validate
from test_actions_validation import MOCK, TODAY, WHATSAPP  # tests/ is on sys.path (pytest rootdir-relative import)


def act(title, due, course=None, kind="deadline"):
    return Action(title, course, kind, due, "later", 0.9, "quote", "doc.pdf", [])


def test_ics_only_contains_dated_actions():
    ics = to_ics(validate(MOCK, WHATSAPP, "whatsapp_groupe.txt", TODAY))
    assert ics.count("BEGIN:VEVENT") == 4 and "TZID=Africa/Casablanca" in ics


def test_ics_timed_event_has_one_hour_and_reminder():
    ics = to_ics([act("Exam Vision", datetime(2026, 12, 12, 9, 0), course="Vision", kind="exam")])
    assert "DTSTART;TZID=Africa/Casablanca:20261212T090000" in ics
    assert "DTEND;TZID=Africa/Casablanca:20261212T100000" in ics
    assert "SUMMARY:[Vision] Exam Vision" in ics
    assert "TRIGGER:-P1D" in ics and "DESCRIPTION:Source: doc.pdf\\nEvidence: quote" in ics
    assert ics.startswith("BEGIN:VCALENDAR") and ics.endswith("END:VCALENDAR") and "\r\n" in ics


def test_ics_date_only_event_is_all_day():
    ics = to_ics([act("Upload video", datetime(2026, 11, 20))])
    assert "DTSTART;VALUE=DATE:20261120" in ics and "DTEND;VALUE=DATE:20261121" in ics


def test_ics_uid_is_stable():
    a = act("Report", datetime(2026, 11, 6, 23, 59))
    uid = lambda ics: next(l for l in ics.split("\r\n") if l.startswith("UID:"))
    assert uid(to_ics([a])) == uid(to_ics([a]))


def test_markdown_table():
    md = to_markdown([act("Report", datetime(2026, 11, 6, 23, 59), course="TALN"), act("Someday", None)])
    lines = md.split("\n")
    assert lines[2] == "| later | 2026-11-06 23:59 | TALN | Report | doc.pdf |"
    assert lines[3] == "| later | -  | - | Someday | doc.pdf |"
