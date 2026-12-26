"""The live paste box: only the hosted copy's card keys go out, no SQL comes in, pastes and callers are capped."""
import pytest
from fastapi.testclient import TestClient

import synth
from proveit import app as app_mod
from proveit import engine
from proveit import public
from proveit.static import CARD_KEYS, RECENT_KEYS, ROUND_KEYS


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    return synth.build(tmp_path_factory.mktemp("store") / "rounds.sqlite")


@pytest.fixture
def make(store, tmp_path, monkeypatch):
    connect = engine.connect
    monkeypatch.setattr(engine, "connect", lambda path=store: connect(path))
    monkeypatch.setattr(app_mod, "DB_PATH", store)
    monkeypatch.setattr(app_mod, "_NAMES", None)
    monkeypatch.setattr(app_mod, "RUNS_DIR", tmp_path / "runs")
    return lambda prefix="", limiter=None: TestClient(public.make_app(prefix, limiter))


def test_a_paste_gets_cards_with_only_the_hosted_keys(make):
    out = make().post("/api/check", json={"text": "Alpha go B on attack.\nAlpha lurk a lot"}).json()
    assert out["live"] and [c["call"] for c in out["cards"]] == ["EVERY TEAM DOES IT", "CHECK THE VOD"]
    for c in out["cards"]:
        assert set(c) <= set(CARD_KEYS) | {"recent", "rounds", "rounds_cut"}
        assert set(c.get("recent") or {}) <= set(RECENT_KEYS)
        for r in c.get("rounds", []):
            assert set(r) <= set(ROUND_KEYS)
    b = out["cards"][0]
    assert (b["x"], b["n"]) == (32, 48)
    assert len(b["rounds"]) == public.STRIP_MAX and b["rounds_cut"] == 48  # the strip is cut, the counts are not


def test_only_three_routes_answer(make):
    c = make()
    assert c.get("/api/health").json()["live"]
    assert c.get("/api/second-act").status_code == 200
    reading = {"team": "Alpha", "measure": {"kind": "site"}}
    for path in ("/api/card", "/api/minimap", "/api/datagrip", "/api/task"):
        assert c.post(path, json={"line": "x", "reading": reading, "sql": "SELECT 1", "id": "a"}).status_code == 404
    assert c.get("/").status_code == 404 and c.get("/api/fields").status_code == 404
    assert c.get("/docs").status_code == 404 and c.get("/openapi.json").status_code == 404


def test_sql_in_the_body_is_ignored(make):
    plain = make().post("/api/check", json={"text": "Alpha go B on attack."}).json()["cards"][0]
    sent = make().post("/api/check", json={"text": "Alpha go B on attack.",
                                            "sql": "SELECT * FROM team_rounds"}).json()["cards"][0]
    assert (sent["x"], sent["n"], sent["sql"]) == (plain["x"], plain["n"], plain["sql"])


def test_routes_sit_under_the_secret_prefix(make):
    c = make("k3y")
    assert c.get("/k3y/api/health").json()["ok"]
    assert c.get("/api/health").status_code == 404
    assert c.post("/api/check", json={"text": "Alpha go B on attack."}).status_code == 404


def test_long_pastes_are_refused(make):
    out = make().post("/api/check", json={"text": "Alpha go B on attack.\n" * (public.MAX_LINES + 1)}).json()
    assert out["cards"] == [] and "too long" in out["error"]
    out = make().post("/api/check", json={"text": "x" * (public.MAX_CHARS + 1)}).json()
    assert out["cards"] == [] and "too long" in out["error"]


def test_callers_are_rate_limited():
    now = [0.0]
    lim = public.Limiter(per_minute=2, per_day=3, day_cap=4, clock=lambda: now[0])
    assert lim.allow("a") is None and lim.allow("a") is None
    assert "minute" in lim.allow("a")
    now[0] = 61
    assert lim.allow("a") is None
    assert "today's limit" in lim.allow("a")
    assert lim.allow("b") is None
    assert "for today" in lim.allow("c")
    now[0] = 61 + 86401
    assert lim.allow("c") is None


def test_a_limited_caller_gets_429_and_no_cards(make):
    c = make(limiter=public.Limiter(per_minute=1))
    assert c.post("/api/check", json={"text": "Alpha go B on attack."}).status_code == 200
    r = c.post("/api/check", json={"text": "Alpha go B on attack."})
    assert r.status_code == 429 and r.json()["cards"] == [] and r.json()["limited"]


def test_a_crash_says_offline_without_details(make, monkeypatch):
    monkeypatch.setattr(app_mod, "check_text", lambda text: 1 / 0)
    r = make().post("/api/check", json={"text": "Alpha go B on attack."})
    assert r.status_code == 500 and r.json()["error"] == public.OFFLINE


def test_the_paste_is_not_logged(make, tmp_path):
    make().post("/api/check", json={"text": "Alpha go B on attack. secret-words-here"})
    log = (tmp_path / "runs" / "checks.jsonl").read_text(encoding="utf-8")
    assert "secret-words-here" not in log and "Alpha" not in log
