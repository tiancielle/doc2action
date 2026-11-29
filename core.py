"""LifeOS core = what a one-shot chatbot cannot do: PERSISTENT state, cross-source CONFLICT detection,
deterministic PLANNING in free slots, proactive INBOX watching, full TRACEABILITY.
Generative AI is used only for extraction (pipeline.py). Everything here is plain, tested code."""
from __future__ import annotations
import hashlib, logging, math, os, re, sqlite3, time
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
import pipeline as P

DEFAULT_EFFORT = {"deadline": 120, "exam": 240, "task": 60, "meeting": 0, "info": 0}   # minutes, editable
SLOTS = [(9, 0), (10, 30), (14, 0), (15, 30)]                                         # 90-min work blocks
BLOCK = timedelta(minutes=90)

def conn(path: str | None = None) -> sqlite3.Connection:
    c = sqlite3.connect(path or os.getenv("LIFEOS_DB", "lifeos.db")); c.row_factory = sqlite3.Row
    c.executescript("""CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY,title TEXT,course TEXT,kind TEXT,due TEXT,
        evidence TEXT,source TEXT,flags TEXT,status TEXT DEFAULT 'todo',effort_min INTEGER,created_at TEXT,confidence REAL);
        CREATE TABLE IF NOT EXISTS processed(file_hash TEXT PRIMARY KEY,name TEXT,at TEXT);""")
    if "confidence" not in {r[1] for r in c.execute("PRAGMA table_info(items)")}:   # migrate older databases
        c.execute("ALTER TABLE items ADD COLUMN confidence REAL")
    return c

def item_id(title: str, due: datetime | None) -> str:
    return hashlib.sha1(f"{P._norm(title)}|{due.date() if due else ''}".encode()).hexdigest()[:12]

def save(c, actions: list[P.Action], file_hashes: dict[str, str] | None = None) -> tuple[int, int]:
    """Persist approved actions. Same action seen again (any source, any day) is NOT duplicated."""
    new = dup = 0
    for a in actions:
        iid = item_id(a.title, a.due)
        if c.execute("SELECT 1 FROM items WHERE id=?", (iid,)).fetchone(): dup += 1; continue
        c.execute("INSERT INTO items(id,title,course,kind,due,evidence,source,flags,status,effort_min,created_at,confidence) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                  (iid, a.title, a.course, a.kind, a.due.isoformat() if a.due else None, a.evidence, a.source,
                   ",".join(a.flags), "todo", DEFAULT_EFFORT.get(a.kind, 60), datetime.now().isoformat(timespec="seconds"), a.confidence))
        new += 1
    for h, name in (file_hashes or {}).items():
        c.execute("INSERT OR IGNORE INTO processed VALUES(?,?,?)", (h, name, datetime.now().isoformat(timespec="seconds")))
    c.commit(); return new, dup

def items(c, include_done=False) -> list[dict]:
    rows = [dict(r) for r in c.execute("SELECT * FROM items ORDER BY due IS NULL, due")]
    for r in rows: r["due"] = datetime.fromisoformat(r["due"]) if r["due"] else None
    return rows if include_done else [r for r in rows if r["status"] != "done"]

def set_status(c, iid: str, status: str): c.execute("UPDATE items SET status=? WHERE id=?", (status, iid)); c.commit()
def set_effort(c, iid: str, minutes: int): c.execute("UPDATE items SET effort_min=? WHERE id=?", (minutes, iid)); c.commit()

log = logging.getLogger("lifeos")

RETRYABLE = {429, 500, 502, 503, 504}

def _retry_after(e: Exception):
    m = re.search(r"retry in ([\d.]+)\s*(ms|s)", str(e))
    return None if not m else float(m.group(1)) / (1000 if m.group(2) == "ms" else 1)

def friendly_error(msg: str) -> str:
    m = msg.lower()
    if "429" in m or "resource_exhausted" in m or "quota" in m: return "Gemini free-tier limit reached (about 5 requests/min). Wait a minute, then try again."
    if "api key" in m or "403" in m or "401" in m or "permission" in m: return "Gemini rejected the API key. Check GEMINI_API_KEY."
    if "404" in m or "not found" in m: return "Model not found. Set ACTIONFLOW_MODEL to a model listed in Google AI Studio."
    return msg[:160]

def retrying(fn, tries: int = 4, base: float = 2.0, sleep=time.sleep):
    """Retry only transient errors (429/5xx/unknown), never client errors (400/403/404) that would just burn quota.
    Honours the server's 'retry in Xs' hint and uses exponential backoff otherwise."""
    def wrapped(*a, **k):
        for n in range(tries):
            try: return fn(*a, **k)
            except Exception as e:
                code = getattr(e, "code", None)
                if (isinstance(code, int) and code not in RETRYABLE) or n == tries - 1: raise
                delay = min(max(base * 2 ** n, (_retry_after(e) or 0) + 0.5), 60)
                log.warning("LLM call failed (%s); retry %d/%d in %.1fs", str(e)[:120], n + 1, tries - 1, delay); sleep(delay)
    return wrapped

# ---------- proactive ingestion: no copy-paste ----------
def sha(path: Path) -> str: return hashlib.sha256(path.read_bytes()).hexdigest()

def scan_inbox(c, folder: str | Path, today: date, llm=P.gemini_extract):
    """Process files never processed before. Returns (actions, {hash: name}, errors).
    A file whose extraction failed is NOT marked as processed, so it can be retried later."""
    acts, hashes, errors = [], {}, []
    for f in sorted(Path(folder).glob("*")):
        if not f.is_file() or f.name.startswith("."): continue
        h = sha(f)
        if c.execute("SELECT 1 FROM processed WHERE file_hash=?", (h,)).fetchone(): continue
        got = P.run([str(f)], today=today, llm=llm)
        bad = [a for a in got if "llm_error" in a.flags]
        if bad: errors.append({"source": f.name, "message": friendly_error(bad[0].evidence)}); continue
        acts += got; hashes[h] = f.name
    return acts, hashes, errors

# ---------- cross-source reasoning (deterministic) ----------
def conflicts(rows: list[dict]) -> list[dict]:
    by_day = defaultdict(list); by_time = defaultdict(list)
    for r in rows:
        if not r["due"]: continue
        by_day[r["due"].date()].append(r)
        if r["due"].hour or r["due"].minute: by_time[r["due"]].append(r)
    out = [{"type": "clash", "when": t, "day": t.date(), "items": v} for t, v in by_time.items() if len(v) > 1]
    out += [{"type": "crunch", "when": d, "day": d, "items": v} for d, v in by_day.items() if len([x for x in v if x["kind"] != "info"]) >= 3]
    return sorted(out, key=lambda x: x["day"])

def _free(day: date, busy: list[tuple[datetime, datetime]], used: set[datetime]):
    for h, m in SLOTS:
        s = datetime(day.year, day.month, day.day, h, m); e = s + BLOCK
        if s in used: continue
        if any(s < be and bs < e for bs, be in busy): continue
        yield s, e

def plan(rows: list[dict], today: date, now: datetime | None = None) -> dict:
    """Place work blocks BEFORE each deadline (latest-first, one block/day/task to spread the effort),
    avoiding timed events. Flags tasks that cannot fit -> deterministic overload detection."""
    now = now or datetime.combine(today, datetime.min.time())
    busy = [(r["due"], r["due"] + timedelta(hours=1)) for r in rows if r["due"] and r["kind"] in ("meeting", "exam") and (r["due"].hour or r["due"].minute)]
    used: set[datetime] = set(); blocks, unplaced = [], []
    todo = [r for r in rows if r["due"] and r["effort_min"] and r["kind"] not in ("meeting", "info") and r["due"].date() >= today]
    for r in sorted(todo, key=lambda r: r["due"]):
        need = math.ceil(r["effort_min"] / 90); placed = 0
        days = [r["due"].date() - timedelta(days=k) for k in range(1, 15)]            # strictly before the due date
        days = [d for d in days if d >= today and d.weekday() < 5]
        while placed < need:
            progress = False
            for d in days:                                                            # latest day first
                slot = next(((s, e) for s, e in reversed(list(_free(d, busy, used))) if s >= now), None)
                if slot:
                    used.add(slot[0]); blocks.append({"id": r["id"], "title": r["title"], "start": slot[0], "end": slot[1]})
                    placed += 1; progress = True
                    if placed == need: break
            if not progress: break
        if placed < need: unplaced.append({**r, "missing_blocks": need - placed})
    return {"blocks": sorted(blocks, key=lambda b: b["start"]), "unplaced": unplaced}

def on_track(rows: list[dict], p: dict, today: date) -> int | None:
    """% of next-7-days workload that is fully scheduled (honest, defined metric - not a vanity number)."""
    horizon = [r for r in rows if r["due"] and today <= r["due"].date() <= today + timedelta(days=7) and r["effort_min"] and r["kind"] not in ("meeting", "info")]
    if not horizon: return None
    bad = {u["id"] for u in p["unplaced"]}
    return round(100 * sum(r["id"] not in bad for r in horizon) / len(horizon))

def brief(rows: list[dict], p: dict, today: date) -> str:
    dated = [r for r in rows if r["due"]]
    urgent = [r for r in dated if (r["due"].date() - today).days <= 2]
    s = f"{len(rows)} open items, {len(urgent)} due within 48h, {len(p['unplaced'])} cannot be fully planned."
    if dated: s += f" Next: {dated[0]['title']} ({dated[0]['due']:%a %d %b})."
    return s

# ---------- demo mode (clearly labelled in the UI): canned extraction so the UI works without an API key ----------
def demo_llm(source: dict, today: date) -> P.RawExtraction:
    A = P.RawAction
    canned = {"whatsapp_groupe.txt": [
        A(title="Submit TP7 answer document", course="TALN", kind="deadline", deadline_iso="2026-11-06T23:59", evidence="à rendre avant vendredi 6 novembre 2026 à 23h59", confidence=.95),
        A(title="Upload tutorial video", course="Textual GenAI", kind="deadline", deadline_iso="2026-11-20", evidence="la vidéo doit être déposée le 20 novembre 2026", confidence=.93),
        A(title="PFA group meeting", kind="meeting", deadline_text="lundi prochain à 14h", evidence="réunion du groupe PFA lundi prochain à 14h", confidence=.85)],
        "annonce_prof.txt": [
        A(title="Final exam - Computer Vision", course="Vision", kind="exam", deadline_iso="2026-12-12T09:00", evidence="aura lieu le 12 décembre 2026 à 09:00 en salle B12", confidence=.97),
        A(title="Hand in corrected TD1", course="Vision", kind="deadline", deadline_text="demain", evidence="Le TD1 corrigé doit être remis demain", confidence=.9)]}
    return P.RawExtraction(actions=canned.get(source["name"], []))
