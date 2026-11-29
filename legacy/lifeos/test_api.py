import importlib, pytest
from fastapi.testclient import TestClient

@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("LIFEOS_DB", str(tmp_path / "t.db")); monkeypatch.setenv("LIFEOS_INBOX", str(tmp_path / "in")); monkeypatch.setenv("LIFEOS_DEMO", "1")
    import api as m; importlib.reload(m); return m, TestClient(m.app)

def test_empty_state_and_health(api):
    _, c = api; assert c.get("/api/health").json() == {"ok": True, "mode": "demo"}
    s = c.get("/api/state").json(); assert s["items"] == [] and s["blocks"] == []

def test_full_flow_extract_review_approve_dedup_done_export(api):
    _, c = api
    d = c.post("/api/extract-samples").json(); assert len(d["actions"]) == 5 and d["hashes"]
    assert any(a["review"] for a in d["actions"])                       # relative dates need review
    ok = [a for a in d["actions"] if a["due"]]
    r = c.post("/api/approve", json={"actions": ok, "hashes": d["hashes"]}).json(); assert r["new"] == len(ok)
    assert c.post("/api/extract-samples").json()["actions"] == []        # files already processed -> never re-extracted
    assert c.post("/api/approve", json={"actions": ok}).json() == {"new": 0, "duplicates": len(ok)}
    s = c.get("/api/state").json(); assert len(s["items"]) == len(ok) and all(i["confidence"] is not None for i in s["items"])
    iid = s["items"][0]["id"]; assert c.patch(f"/api/items/{iid}", json={"status": "done"}).status_code == 200
    assert [i for i in c.get("/api/state").json()["items"] if i["id"] == iid][0]["status"] == "done"
    ics = c.get("/api/export.ics"); assert ics.status_code == 200 and "BEGIN:VEVENT" in ics.text

def test_validation_errors(api):
    m, c = api
    assert c.post("/api/extract", files=[("files", ("virus.exe", b"x"))]).status_code == 415
    m.MAX_BYTES = 10
    assert c.post("/api/extract", files=[("files", ("big.txt", b"x" * 50))]).status_code == 413
    assert c.post("/api/approve", json={"actions": [{"title": "No date"}]}).status_code == 422
    assert c.patch("/api/items/nope", json={"status": "done"}).status_code == 404
    assert c.patch("/api/items/nope", json={"status": "weird"}).status_code == 422

def test_retry_recovers_then_gives_up():
    import core
    calls = {"n": 0}
    def flaky():
        calls["n"] += 1
        if calls["n"] < 3: raise RuntimeError("429")
        return "ok"
    assert core.retrying(flaky, sleep=lambda s: None)() == "ok" and calls["n"] == 3
    def dead(): raise RuntimeError("down")
    with pytest.raises(RuntimeError): core.retrying(dead, sleep=lambda s: None)()


def test_llm_failure_is_reported_not_swallowed(api):
    m, c = api
    def boom(s, t): raise RuntimeError("400 INVALID_ARGUMENT")
    m.LLM = boom
    d = c.post("/api/extract-samples").json()
    assert d["actions"] == [] and d["hashes"] == {} and len(d["errors"]) == 2
