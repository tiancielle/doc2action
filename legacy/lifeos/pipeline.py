"""ActionFlow - turns heterogeneous academic info (text, PDF, DOCX, image) into validated, calendar-ready actions.
Design rule: the LLM only does what needs language understanding (extraction).
Everything else (dates, priority, dedup, evidence check, export) is deterministic code."""
from __future__ import annotations
import json, os, re, hashlib, time, threading
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Literal, Optional
from pydantic import BaseModel, Field, ValidationError

REF_TZ = "Africa/Casablanca"
MODEL = os.getenv("ACTIONFLOW_MODEL", "gemini-2.5-flash")

# ---------- 1. Schema the LLM must respect (structured output) ----------
class RawAction(BaseModel):
    title: str = Field(description="Short imperative title, e.g. 'Submit TP7 answer document'")
    course: Optional[str] = Field(None, description="Course/module name if stated")
    kind: Literal["deadline", "exam", "meeting", "task", "info"] = "task"
    deadline_iso: Optional[str] = Field(None, description="YYYY-MM-DD or YYYY-MM-DDTHH:MM ONLY if the date is explicit in the source, else null")
    deadline_text: Optional[str] = Field(None, description="Date expression exactly as written (e.g. 'next Friday', 'avant jeudi 18h') if not explicit")
    evidence: str = Field(description="Verbatim quote (<=25 words) from the source that justifies this action")
    confidence: float = Field(ge=0, le=1)

class RawExtraction(BaseModel):
    actions: list[RawAction]

SYSTEM_PROMPT = """You are an extraction engine for a student's personal assistant.
Today's date is {today} ({weekday}), timezone {tz}. Inputs may be in French, English or Darija mixed.
Extract ONLY actions that are explicitly present in the source: deadlines, exams, meetings, things to submit/prepare.
Rules:
1. Never invent a date. If the date is explicit, fill deadline_iso. If relative ("vendredi prochain"), copy it to deadline_text and leave deadline_iso null. If absent, leave both null.
2. 'evidence' must be a verbatim quote from the source.
3. Ignore chit-chat. If nothing actionable, return an empty list.
4. Output must follow the JSON schema, nothing else."""

# ---------- 2. Deterministic ingestion ----------
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}

def read_source(path: str | Path) -> dict:
    """Return {'name', 'text' (may be ''), 'image_bytes' (or None), 'mime'}."""
    p = Path(path); ext = p.suffix.lower()
    if ext in IMAGE_EXT:
        mime = "image/png" if ext == ".png" else "image/webp" if ext == ".webp" else "image/jpeg"
        return {"name": p.name, "text": "", "image_bytes": p.read_bytes(), "mime": mime}
    if ext == ".pdf":
        from pypdf import PdfReader
        text = "\n".join((pg.extract_text() or "") for pg in PdfReader(str(p)).pages)
    elif ext == ".docx":
        import docx
        d = docx.Document(str(p))
        text = "\n".join(par.text for par in d.paragraphs)
    else:
        text = p.read_text(encoding="utf-8", errors="ignore")
    return {"name": p.name, "text": text, "image_bytes": None, "mime": None}

# ---------- 3. LLM call (the ONLY generative step) ----------
LLMFn = Callable[[dict, date], RawExtraction]

_last_call = [0.0]; _lock = threading.Lock()

def _throttle():
    """Free tier = ~5 requests/min. Space calls out instead of burning quota on 429s (set GEMINI_MIN_INTERVAL=0 on a paid key)."""
    gap = float(os.getenv("GEMINI_MIN_INTERVAL", "13"))
    with _lock:
        wait = _last_call[0] + gap - time.monotonic()
        if wait > 0: time.sleep(wait)
        _last_call[0] = time.monotonic()

def gemini_extract(source: dict, today: date) -> RawExtraction:
    from google import genai
    from google.genai import types
    _throttle()
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(api_version="v1beta"))
    system = SYSTEM_PROMPT.format(today=today.isoformat(), weekday=today.strftime("%A"), tz=REF_TZ)
    parts = []
    if source["image_bytes"]:
        parts.append(types.Part.from_bytes(data=source["image_bytes"], mime_type=source["mime"]))
    # instructions are inlined in the content (works on every API version; avoids the 'developer instruction' 400)
    parts.append(system + "\n\n--- SOURCE ---\n" + (source["text"] or "Extract the actions from the attached image."))
    resp = client.models.generate_content(
        model=MODEL, contents=parts,
        config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json", response_schema=RawExtraction))
    return RawExtraction.model_validate_json(resp.text)

# ---------- 4. Deterministic validation / enrichment ----------
@dataclass
class Action:
    title: str; course: Optional[str]; kind: str
    due: Optional[datetime]; priority: str; confidence: float
    evidence: str; source: str; flags: list[str]

def _norm(s: str) -> str:
    return re.sub(r"\W+", " ", s.lower()).strip()


WEEKDAYS = {"lundi":0,"mardi":1,"mercredi":2,"jeudi":3,"vendredi":4,"samedi":5,"dimanche":6,
            "monday":0,"tuesday":1,"wednesday":2,"thursday":3,"friday":4,"saturday":5,"sunday":6}

def _parse_time(txt: str) -> tuple[int, int]:
    m = re.search(r"(\d{1,2})\s*(?:h|:)\s*(\d{2})?", txt)            # 14h, 14h30, 14:30
    if m: return int(m.group(1)), int(m.group(2) or 0)
    m = re.search(r"(\d{1,2})\s*(am|pm)\b", txt)                    # 2pm
    if m: return (int(m.group(1)) % 12) + (12 if m.group(2) == "pm" else 0), 0
    return 0, 0

def parse_relative(txt: str, today: date) -> Optional[datetime]:
    """Deterministic FR/EN resolver: weekday names, demain/tomorrow, apres-demain. Next occurrence strictly after today."""
    t = txt.lower()
    h, mi = _parse_time(t)
    base = None
    if re.search(r"apr[eè]s[- ]demain|day after tomorrow", t): base = today + timedelta(days=2)
    elif re.search(r"\bdemain\b|\btomorrow\b", t): base = today + timedelta(days=1)
    else:
        for name, idx in WEEKDAYS.items():
            if re.search(rf"\b{name}\b", t):
                delta = (idx - today.weekday()) % 7 or 7
                base = today + timedelta(days=delta); break
    return datetime(base.year, base.month, base.day, h, mi) if base else None

def resolve_date(a: RawAction, today: date) -> tuple[Optional[datetime], list[str]]:
    flags = []
    if a.deadline_iso:
        try:
            d = datetime.fromisoformat(a.deadline_iso)
            return d, flags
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
    if due is None: return "unscheduled"
    days = (due.date() - today).days
    return "overdue" if days < 0 else "urgent" if days <= 2 else "soon" if days <= 7 else "later"

def validate(raw: RawExtraction, source: dict, today: date) -> list[Action]:
    out, seen = [], set()
    src_norm = _norm(source["text"]) if source["text"] else None
    for a in raw.actions:
        due, flags = resolve_date(a, today)
        if src_norm is not None and _norm(a.evidence) not in src_norm:
            flags.append("evidence_not_in_source")      # possible hallucination -> human must check
        if a.confidence < 0.6: flags.append("low_confidence")
        if due and due.date() < today: flags.append("date_in_past")
        key = (_norm(a.title), due.date() if due else None)
        if key in seen: continue                         # dedup
        seen.add(key)
        out.append(Action(a.title.strip(), a.course, a.kind, due, priority_for(due, today),
                          a.confidence, a.evidence, source["name"], flags))
    order = {"overdue": 0, "urgent": 1, "soon": 2, "later": 3, "unscheduled": 4}
    return sorted(out, key=lambda x: (order[x.priority], x.due or datetime.max))

def needs_review(a: Action) -> bool:
    return any(f in a.flags for f in ("evidence_not_in_source", "low_confidence", "date_unparseable",
                                      "invalid_iso_date", "date_in_past", "relative_date_resolved", "no_date"))

# ---------- 5. Deterministic export (after human approval) ----------
def to_ics(actions: list[Action]) -> str:
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//ActionFlow//EN", "CALSCALE:GREGORIAN"]
    for a in actions:
        if not a.due: continue
        uid = hashlib.sha1(f"{a.title}{a.due}".encode()).hexdigest()[:16] + "@actionflow"
        has_time = a.due.hour or a.due.minute
        start = a.due.strftime("%Y%m%dT%H%M%S") if has_time else a.due.strftime("%Y%m%d")
        end = (a.due + timedelta(hours=1)).strftime("%Y%m%dT%H%M%S") if has_time else (a.due + timedelta(days=1)).strftime("%Y%m%d")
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
    rows = ["| Priority | Due | Course | Action | Source |", "|---|---|---|---|---|"]
    for a in actions:
        rows.append(f"| {a.priority} | {a.due:%Y-%m-%d %H:%M}" if a.due else f"| {a.priority} | - ")
        rows[-1] += f" | {a.course or '-'} | {a.title} | {a.source} |"
    return "\n".join(rows)

# ---------- Orchestration ----------
def run(paths: list[str], today: Optional[date] = None, llm: LLMFn = gemini_extract) -> list[Action]:
    today = today or date.today()
    results: list[Action] = []
    for p in paths:
        src = read_source(p)
        try:
            raw = llm(src, today)
        except (ValidationError, Exception) as e:       # fallback: never crash the batch
            results.append(Action(f"[EXTRACTION FAILED] {src['name']}", None, "info", None,
                                  "unscheduled", 0.0, str(e)[:120], src["name"], ["llm_error"]))
            continue
        results += validate(raw, src, today)
    return results

if __name__ == "__main__":
    import sys
    acts = run(sys.argv[1:])
    print(to_markdown(acts))
