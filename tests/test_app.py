"""The verdict sheet's API on the synthetic store: every paste gets cards, never a stack trace."""
import json

import pytest
from fastapi.testclient import TestClient

import synth
from proveit import app as app_mod
from proveit import engine
from proveit import eval as ev


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    return synth.build(tmp_path_factory.mktemp("store") / "rounds.sqlite")


@pytest.fixture
def client(store, tmp_path, monkeypatch):
    connect = engine.connect
    monkeypatch.setattr(engine, "connect", lambda path=store: connect(path))
    monkeypatch.setattr(app_mod, "DB_PATH", store)
    monkeypatch.setattr(app_mod, "_NAMES", None)
    monkeypatch.setattr(app_mod, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(app_mod, "QUERIES_DIR", tmp_path / "queries")
    monkeypatch.setattr(app_mod, "TASKS_DIR", tmp_path / "tasks")
    monkeypatch.setattr(app_mod, "find_datagrip", lambda: None)
    return TestClient(app_mod.app)


def check(client, text):
    r = client.post("/api/check", json={"text": text})
    assert r.status_code == 200
    return r.json()


def test_health(client):
    h = client.get("/api/health").json()
    assert h["ok"] and h["store"] and h["team_rounds"] > 0 and h["rules_current"]


def test_the_sheet_and_its_files_are_served(client):
    assert "Prove It" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200


def test_empty_paste_says_so(client):
    out = check(client, "   \n ")
    assert out["empty"] and out["cards"] == [] and out["message"]


def test_a_paste_gets_one_stamped_card_per_claim(client, tmp_path):
    out = check(client, "Alpha go B on attack.\nAlpha lurk a lot\nAlpha win the pistol round.")
    stamps = [c["stamp"] for c in out["cards"]]
    # only Alpha plants in its league, so its B rate is the league's: true, but it tells nothing apart
    # and 6 of 8 pistols is an interval that reaches below "usually"
    assert stamps == ["TRUE BUT NOT A TELL", "CAN'T OBSERVE", "TOO FEW ROUNDS"]
    b = out["cards"][0]
    assert (b["x"], b["n"]) == (32, 48)  # B on rounds 1-8 of 12 attack rounds, four maps
    assert len(b["rounds"]) == b["n"] and b["headline"] and b["sql"].startswith("SELECT")
    assert out["cards"][1]["detector"] is True
    log = [json.loads(ln) for ln in (tmp_path / "runs" / "checks.jsonl").read_text().splitlines()]
    assert log[-1]["stamps"] == stamps and log[-1]["ms"] >= 0


def test_every_card_makes_a_call_with_one_action(client):
    out = check(client, "Alpha go B on attack.\nAlpha lurk a lot\nAlpha win the pistol round.\n"
                        "Alpha often open with the Operator.")
    assert [c["call"] for c in out["cards"]] == ["EVERY TEAM DOES IT", "CHECK THE VOD", "CAN'T TELL YET", "WRONG"]
    p = [c["prepare"] for c in out["cards"]]
    assert p[0].startswith("No special plan: it is true (67%), but the league's 67% (32 of 48) is inside")
    assert p[1] == "Check the VOD: lurks is in the data, but Prove It does not count it yet."
    assert p[2] == "Can't tell yet: won in 6 of 8 rounds (75%); the 90% range 46%-91% still includes 50%."
    assert p[3] == ("Don't plan for it: opened with the Operator in 8 of 48 rounds (17%), "
                    "not \"often\" (at least 35%).")


def test_no_store_is_a_data_error_card_not_a_crash(client, tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "connect", lambda path=None: (_ for _ in ()).throw(engine.DataError("no store")))
    out = check(client, "Alpha go B on attack.\nTheir fakes are good.")
    assert [c["stamp"] for c in out["cards"]] == ["DATA ERROR", "CAN'T OBSERVE"]
    assert out["cards"][0]["message"]


def test_edited_sql_reruns_and_bad_sql_is_refused(client):
    card = check(client, "Alpha go B on attack.")["cards"][0]
    edited = card["sql"].replace("'B'", "'A'")
    again = client.post("/api/card", json={"id": card["id"], "line": card["line"], "reading": card["reading"],
                                           "sql": edited}).json()
    assert (again["x"], again["n"], again["edited"]) == (16, 48, True)
    bad = client.post("/api/card", json={"line": card["line"], "reading": card["reading"],
                                         "sql": "DELETE FROM team_rounds"}).json()
    assert bad["stamp"] == "DATA ERROR" and "SELECT" in bad["message"]


def test_minimap_draws_the_counted_rounds_and_says_why_when_it_cannot(client):
    cards = check(client, "Alpha go B on attack.\nAlpha lurk a lot\nAlpha are strong on Haven.")["cards"]
    m = client.post("/api/minimap", json={"line": cards[0]["line"], "reading": cards[0]["reading"]}).json()
    assert (m["n"], m["placed"]) == (48, 48) and [x["map"] for x in m["maps"]][0] == "haven"
    assert sum(p[2] for x in m["maps"] for p in x["points"]) == 32
    assert client.post("/api/minimap", json={"line": cards[1]["line"], "reading": cards[1]["reading"]}).json() == {
        "why": "Nothing was counted, so there is nothing to draw.", "maps": []}
    whole = client.post("/api/minimap", json={"line": cards[2]["line"], "reading": cards[2]["reading"]}).json()
    assert whole["maps"] == [] and "whole maps" in whole["why"]
    bad = client.post("/api/minimap", json={"line": cards[0]["line"], "reading": cards[0]["reading"],
                                            "sql": "DELETE FROM team_rounds"}).json()
    assert bad["maps"] == [] and bad["why"].startswith("DATA ERROR")


def test_datagrip_writes_the_query_file(client, tmp_path):
    card = check(client, "Alpha go B on attack.")["cards"][0]
    out = client.post("/api/datagrip", json={"id": card["id"], "line": card["line"], "sql": card["sql"],
                                             "team": "Alpha"}).json()
    assert out["ok"] and out["launched"] is None
    body = (tmp_path / "queries" / f"{card['id']}.sql").read_text(encoding="utf-8")
    assert "WHERE team = 'Alpha'" in body


def test_datagrip_query_for_a_pool_card_reads_pool_columns(client, tmp_path):
    card = check(client, "Alpha's map pool is much bigger and better.")["cards"][0]
    assert card["unit"] == "pool"
    client.post("/api/datagrip", json={"id": card["id"], "line": card["line"], "sql": card["sql"], "team": "Alpha"})
    body = (tmp_path / "queries" / f"{card['id']}.sql").read_text(encoding="utf-8")
    assert "FROM team_pool WHERE team = 'Alpha'" in body and "maps_won, maps_lost" in body
    assert "round_num" not in body


def test_eval_page_shows_what_the_cli_prints(client, tmp_path, monkeypatch):
    reading = {"observable": True, "team": "Alpha", "unit": "pool", "measure": {"kind": "map_pool"},
               "claim": {"op": "above_league"}}
    card = {"stamp": "TOO FEW ROUNDS", "x": 1, "n": 2}
    cache = {"sha256": {"synthetic": "test"}, "made_at": "test", "cold_run": {"lines": 1},
             "items": {"test": {"readings": [reading], "cards": [card], "hand_cards": [card]}}}
    labels = {"made_by": "synthetic", "stamps": {"TOO FEW ROUNDS": 1}, "labels": {"test": [card]}}
    cache_path, labels_path = tmp_path / "cache.json", tmp_path / "labels.json"
    cache_path.write_text(json.dumps(cache), encoding="utf-8")
    labels_path.write_text(json.dumps(labels), encoding="utf-8")
    monkeypatch.setattr(ev, "CACHE", cache_path)
    monkeypatch.setattr(ev, "LABELS", labels_path)
    monkeypatch.setattr(ev, "inputs_sha256", lambda: {"synthetic": "test"})
    monkeypatch.setattr(ev, "load_items", lambda: [{"id": "test", "source": "public", "text": "Alpha's pool",
                                                    "hand": [reading]}])
    page = client.get("/eval.html")
    assert page.status_code == 200 and "static/eval.js" in page.text
    assert client.get("/static/eval.js").status_code == 200
    got = client.get("/api/eval").json()
    want = json.loads(json.dumps(ev.evaluate(rebuild=False)))
    for k in ("parse", "stamp", "misses", "stamp_misses", "engine_vs_labels", "committed", "cold_run", "note"):
        assert got[k] == want[k]
    assert got["parse"]["public"]["lines_right"] == got["stamp"]["public"]["agree"] == 1


def test_eval_page_never_rebuilds_a_stale_cache(client, monkeypatch):
    before = ev.CACHE.read_bytes()
    monkeypatch.setattr(ev, "inputs_sha256", lambda: {"code": "changed"})
    out = client.get("/api/eval").json()
    assert "out of date" in out["error"] and ev.CACHE.read_bytes() == before


def test_detector_task_file(client, tmp_path):
    card = check(client, "# Alpha\n- They lurk a lot")["cards"][0]
    assert card["detector"] and card["team"] == "Alpha"
    client.post("/api/task", json={"id": card["id"], "line": card["line"], "what": card["what"],
                                   "reason": card["reason"], "team": card["team"]})
    body = (tmp_path / "tasks" / f"{card['id']}.md").read_text(encoding="utf-8")
    assert "lurks" in body and "Alpha, latest 12 rounds" in body
    refs = [ln for ln in body.splitlines() if ln.startswith("| ") and not ln.startswith("| series")]
    assert len(refs) == 12 and all(ln.count("|") == 5 for ln in refs)  # series, map, round, label: no round data
