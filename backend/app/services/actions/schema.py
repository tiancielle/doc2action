"""Action extraction data model.

Ported from LifeOS (legacy/lifeos/pipeline.py, author: Malak).
The LLM fills RawExtraction (structured JSON output); everything after that is
deterministic code (see validation.py, planner.py, calendar_export.py).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

# Reference timezone used for relative dates and calendar export
REF_TZ = "Africa/Casablanca"

ActionKind = Literal["deadline", "exam", "meeting", "task", "info"]


class RawAction(BaseModel):
    """One action as returned by the LLM (before any validation)."""
    title: str = Field(description="Short imperative title, e.g. 'Submit TP7 answer document'")
    course: Optional[str] = Field(None, description="Course/module name if stated")
    kind: ActionKind = "task"
    deadline_iso: Optional[str] = Field(
        None, description="YYYY-MM-DD or YYYY-MM-DDTHH:MM ONLY if the date is explicit in the source, else null")
    deadline_text: Optional[str] = Field(
        None, description="Date expression exactly as written (e.g. 'next Friday', 'avant jeudi 18h') if not explicit")
    evidence: str = Field(description="Verbatim quote (<=25 words) from the source that justifies this action")
    confidence: float = Field(ge=0, le=1)


class RawExtraction(BaseModel):
    """Structured-output schema the LLM must respect."""
    actions: list[RawAction]


@dataclass
class Action:
    """A validated action: resolved date, deterministic priority, review flags, source traceability."""
    title: str
    course: Optional[str]
    kind: str
    due: Optional[datetime]
    priority: str
    confidence: float
    evidence: str
    source: str
    flags: list[str] = field(default_factory=list)
