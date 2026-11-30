from datetime import date, datetime
import core as C, pipeline as P

TODAY = date(2026, 10, 31)  # Saturday
def mk(c, title, due, kind="deadline", flags=()):
    a = P.Action(title, "X", kind, due, "later", .9, "q", "src", list(flags)); return C.save(c, [a])

def test_persistence_and_cross_day_dedup(tmp_path):
    c = C.conn(str(tmp_path / "t.db")); d = datetime(2026, 11, 6, 23, 59)
    assert mk(c, "Submit TP7", d) == (1, 0)
    assert mk(c, "submit  TP7!", d) == (0, 1)               # same action, other wording/day/source -> not duplicated
    assert len(C.items(c)) == 1

def test_inbox_processes_each_file_once(tmp_path):
    c = C.conn(str(tmp_path / "t.db")); (tmp_path / "in").mkdir()
    (tmp_path / "in" / "a.txt").write_text("hello")
    acts, h, errs = C.scan_inbox(c, tmp_path / "in", TODAY, llm=lambda s, t: P.RawExtraction(actions=[]))
    C.save(c, [], h)
    acts2, h2, _ = C.scan_inbox(c, tmp_path / "in", TODAY, llm=lambda s, t: 1 / 0)    # would crash if it re-processed
    assert h2 == {}

def test_conflict_detection(tmp_path):
    c = C.conn(str(tmp_path / "t.db")); t = datetime(2026, 11, 9, 14, 0)
    mk(c, "Meeting A", t, "meeting"); mk(c, "Exam B", t, "exam")
    for i in range(3): mk(c, f"Rendu {i}", datetime(2026, 11, 12, 23, 59 - i))
    types = {x["type"] for x in C.conflicts(C.items(c))}
    assert types == {"clash", "crunch"}

def test_plan_blocks_before_deadline_and_not_on_busy_slot(tmp_path):
    c = C.conn(str(tmp_path / "t.db"))
    mk(c, "Report", datetime(2026, 11, 6, 23, 59))                       # 120 min -> 2 blocks
    mk(c, "Meeting", datetime(2026, 11, 5, 14, 0), "meeting")            # busy 14:00-15:00 on Thu
    p = C.plan(C.items(c), TODAY)
    bl = [b for b in p["blocks"] if b["title"] == "Report"]
    assert len(bl) == 2 and all(b["end"] < datetime(2026, 11, 6, 23, 59) for b in bl)
    assert all(b["start"].date() < date(2026, 11, 6) and b["start"].weekday() < 5 for b in bl)
    assert not any(b["start"] == datetime(2026, 11, 5, 14, 0) for b in bl)
    assert len({b["start"] for b in bl}) == 2

def test_overload_is_detected(tmp_path):
    c = C.conn(str(tmp_path / "t.db"))
    mk(c, "Giant project", datetime(2026, 11, 3, 23, 59))               # due Tue; only Mon free = 4 slots
    C.set_effort(c, C.items(c)[0]["id"], 1200)                           # 20h = 14 blocks
    p = C.plan(C.items(c), TODAY)
    assert p["unplaced"] and p["unplaced"][0]["missing_blocks"] > 0
    assert C.on_track(C.items(c), p, TODAY) == 0

def test_on_track_score(tmp_path):
    c = C.conn(str(tmp_path / "t.db")); mk(c, "Easy", datetime(2026, 11, 6, 23, 59))
    assert C.on_track(C.items(c), C.plan(C.items(c), TODAY), TODAY) == 100


def test_failed_file_is_reported_and_not_marked_processed(tmp_path):
    c = C.conn(str(tmp_path / "t.db")); (tmp_path / "in").mkdir(); (tmp_path / "in" / "a.txt").write_text("hello")
    def boom(s, t): raise RuntimeError("429 RESOURCE_EXHAUSTED quota")
    acts, h, errs = C.scan_inbox(c, tmp_path / "in", TODAY, llm=boom)
    assert acts == [] and h == {} and "free-tier" in errs[0]["message"]
    acts, h, errs = C.scan_inbox(c, tmp_path / "in", TODAY, llm=lambda s, t: P.RawExtraction(actions=[]))
    assert h and not errs                                  # retried successfully because it was never marked processed

def test_retry_policy():
    class Api(Exception):
        def __init__(self, code, msg): super().__init__(msg); self.code = code
    n = {"c": 0}
    def bad_request(): n["c"] += 1; raise Api(400, "invalid")
    try: C.retrying(bad_request, sleep=lambda s: None)()
    except Api: pass
    assert n["c"] == 1                                     # 400 is never retried (would only burn quota)
    waits = []; k = {"c": 0}
    def limited():
        k["c"] += 1
        if k["c"] == 1: raise Api(429, "Please retry in 5.9s")
        return "ok"
    assert C.retrying(limited, sleep=waits.append)() == "ok" and waits[0] >= 6.4   # honours the server hint
