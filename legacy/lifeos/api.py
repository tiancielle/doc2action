"""LifeOS API (FastAPI). The React frontend talks to this; all logic lives in core.py / pipeline.py.
Run:  uv run uvicorn api:app --reload --port 8000"""
import logging, os, time
from datetime import date, datetime
from pathlib import Path
from typing import Optional
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import core as C, pipeline as P

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("lifeos")
ROOT = Path(__file__).parent
DEMO = os.getenv("LIFEOS_DEMO") == "1" or "GEMINI_API_KEY" not in os.environ
LLM = C.retrying(C.demo_llm if DEMO else P.gemini_extract)
INBOX = Path(os.getenv("LIFEOS_INBOX", ROOT / "inbox")); INBOX.mkdir(exist_ok=True)
ALLOWED = {".txt", ".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp"}
MAX_BYTES = 10 * 1024 * 1024
log.info("LifeOS API starting in %s mode", "DEMO" if DEMO else "GEMINI")

app = FastAPI(title="LifeOS API", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["*"], allow_headers=["*"])

@app.middleware("http")
async def timing(request, call_next):
    t = time.perf_counter(); r = await call_next(request)
    log.info("%s %s -> %s in %.0f ms", request.method, request.url.path, r.status_code, (time.perf_counter() - t) * 1000); return r

def get_c():
    c = C.conn()
    try: yield c
    finally: c.close()

class ActionIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    course: Optional[str] = None
    kind: str = "task"
    due: Optional[datetime] = None
    confidence: float = Field(0.0, ge=0, le=1)
    evidence: str = ""
    source: str = ""
    flags: list[str] = []

class ApproveIn(BaseModel):
    actions: list[ActionIn]
    hashes: dict[str, str] = {}

class StatusIn(BaseModel):
    status: str = Field(pattern="^(todo|done)$")

def dump_action(a: P.Action) -> dict:
    return {"title": a.title, "course": a.course, "kind": a.kind, "due": a.due.isoformat() if a.due else None, "priority": a.priority,
            "confidence": a.confidence, "evidence": a.evidence, "source": a.source, "flags": a.flags, "review": P.needs_review(a)}

def scan(c) -> dict:
    t = time.perf_counter()
    acts, hashes, errors = C.scan_inbox(c, INBOX, date.today(), LLM)
    log.info("scan: %d ok file(s), %d failed, %d action(s), %.1fs", len(hashes), len(errors), len(acts), time.perf_counter() - t)
    return {"actions": [dump_action(a) for a in acts], "hashes": hashes, "errors": errors}

def dated_open(c, today: date):
    rows = C.items(c, include_done=True); open_ = [r for r in rows if r["status"] != "done"]
    return rows, open_, C.plan(open_, today), C.conflicts(open_)

@app.get("/api/health")
def health(): return {"ok": True, "mode": "demo" if DEMO else "gemini"}

@app.get("/api/state")
def state(today: Optional[date] = None, c=Depends(get_c)):
    today = today or date.today(); rows, _, p, al = dated_open(c, today)
    iso = lambda d: d.isoformat() if d else None
    return {"mode": "demo" if DEMO else "gemini",
            "items": [{**r, "due": iso(r["due"]), "flags": [f for f in (r["flags"] or "").split(",") if f]} for r in rows],
            "blocks": [{"id": b["id"], "title": b["title"], "start": iso(b["start"])} for b in p["blocks"]],
            "unplaced": [{"id": u["id"], "title": u["title"], "missing_blocks": u["missing_blocks"]} for u in p["unplaced"]],
            "alerts": [{"type": a["type"], "when": iso(min(i["due"] for i in a["items"])), "items": [{"title": i["title"]} for i in a["items"]]} for a in al]}

@app.post("/api/extract")
def extract(files: list[UploadFile] = File(...), c=Depends(get_c)):
    for f in files:
        name = Path(f.filename or "").name
        if Path(name).suffix.lower() not in ALLOWED: raise HTTPException(415, f"Unsupported file type: {name or 'unnamed'}")
        data = f.file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES: raise HTTPException(413, f"{name} is larger than {MAX_BYTES // 1048576} MB")
        (INBOX / name).write_bytes(data)
    return scan(c)

@app.post("/api/extract-samples")
def extract_samples(c=Depends(get_c)):
    for f in (ROOT / "samples").glob("*.txt"): (INBOX / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    return scan(c)

@app.post("/api/approve")
def approve(body: ApproveIn, c=Depends(get_c)):
    if any(a.due is None for a in body.actions): raise HTTPException(422, "Every approved action needs a due date.")
    acts = [P.Action(a.title.strip(), a.course, a.kind, a.due.replace(tzinfo=None), "later", a.confidence, a.evidence, a.source, a.flags) for a in body.actions]
    new, dup = C.save(c, acts, body.hashes); log.info("approve: %d new, %d duplicate", new, dup)
    return {"new": new, "duplicates": dup}

@app.patch("/api/items/{item_id}")
def patch_item(item_id: str, body: StatusIn, c=Depends(get_c)):
    if not c.execute("SELECT 1 FROM items WHERE id=?", (item_id,)).fetchone(): raise HTTPException(404, "Unknown item")
    C.set_status(c, item_id, body.status); return {"ok": True}

@app.get("/api/export.ics")
def export_ics(c=Depends(get_c)):
    _, open_, p, _ = dated_open(c, date.today())
    ev = [P.Action(r["title"], r["course"], r["kind"], r["due"], "", 1, r["evidence"] or "", r["source"] or "", []) for r in open_ if r["due"]]
    ev += [P.Action("Work: " + b["title"], None, "task", b["start"], "", 1, "planned block", "LifeOS planner", []) for b in p["blocks"]]
    return Response(P.to_ics(ev), media_type="text/calendar", headers={"Content-Disposition": 'attachment; filename="lifeos.ics"'})

DIST = ROOT / "frontend" / "dist"          # production: `npm run build` then a single server serves everything
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")
    @app.get("/{path:path}")
    def spa(path: str): return FileResponse(DIST / "index.html")
