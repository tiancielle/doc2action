// Thin client: every call goes through /api (proxied to FastAPI by Vite in dev, same origin in production).
const localISO = () => new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 10);
const j = async (r) => {
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch {} throw new Error(typeof m === "string" ? m : JSON.stringify(m)); }
  return r.json();
};
const JSONH = { "Content-Type": "application/json" };
export const api = {
  state: () => fetch(`/api/state?today=${localISO()}`).then(j),
  extract: (fd) => fetch("/api/extract", { method: "POST", body: fd }).then(j),
  samples: () => fetch("/api/extract-samples", { method: "POST" }).then(j),
  approve: (b) => fetch("/api/approve", { method: "POST", headers: JSONH, body: JSON.stringify(b) }).then(j),
  patch: (id, status) => fetch(`/api/items/${id}`, { method: "PATCH", headers: JSONH, body: JSON.stringify({ status }) }).then(j),
};
