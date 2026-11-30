# LifeOS AI — full stack (FastAPI + React)

```
lifeos-fullstack/
├── api.py            FastAPI: /api/state, /extract, /approve, /items/{id}, /export.ics (retry, logs, validation)
├── core.py           persistence (SQLite), conflicts, planner, inbox watcher, retry
├── pipeline.py       the ONLY generative step (Gemini) + deterministic validation
├── frontend/         React (Vite) dashboard
└── test_*.py         16 tests, no API key needed
```

## Run in Cursor (2 terminals)
**Terminal 1 — backend**
```bash
uv venv && source .venv/bin/activate
uv pip install -r requirements.txt
uv run pytest -q                                  # 16 passed
uv run uvicorn api:app --reload --port 8000       # demo mode if no key
```
Real extraction: `export GEMINI_API_KEY=...` before starting (free key from Google AI Studio).
Optional model override: `export ACTIONFLOW_MODEL=...`.

**Terminal 2 — frontend** (needs Node 18+)
```bash
cd frontend
npm install
npm run dev                                       # http://localhost:5173
```
Click **Try with the sample files** → review → **Save**. Then try search (`/`), sort, filters, **Export .ics**.

## One-server mode (for the demo/video)
```bash
cd frontend && npm run build && cd ..
uv run uvicorn api:app --port 8000                # open http://localhost:8000
```

## Where to change the look
`frontend/src/styles.css` — colors are the CSS variables at the top (`--blue`, `--sky`, `--red`, `--bg`...).
