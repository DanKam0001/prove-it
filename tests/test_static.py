"""The hosted read-only copy carries the cards and the strip tiles only, and only when they equal the proof run."""
import json

import pytest

import synth
from proveit import app as app_mod
from proveit import engine, static

DOC = "# Alpha\n- They go B on attack.\n- They are strong on Haven.\n- They lurk a lot"
CARD_KEYS = set(static.CARD_KEYS) | {"recent", "rounds"}


@pytest.fixture
def data(tmp_path_factory, monkeypatch):
    store = synth.build(tmp_path_factory.mktemp("store") / "rounds.sqlite")
    connect = engine.connect
    monkeypatch.setattr(engine, "connect", lambda path=store: connect(path))
    monkeypatch.setattr(app_mod, "DB_PATH", store)
    monkeypatch.setattr(app_mod, "_NAMES", None)
    return static.payload(DOC, "# Alpha\n- They go A on attack.")


def test_only_aggregates_and_strip_tiles_go_in(data):
    assert [c["stamp"] for c in data["cards"]][2] == "CAN'T OBSERVE"
    assert {c["unit"] for c in data["cards"] if "rounds" in c} == {"round", "map"}
    for c in data["cards"]:
        assert set(c) <= CARD_KEYS
        for r in c.get("rounds", []):
            assert set(r) <= set(static.ROUND_KEYS)
    values = json.dumps([{k: v for k, v in c.items() if k != "sql"} for c in data["cards"]])
    assert "series_id" not in values and "played_on" not in values and '"s1"' not in values


def test_no_position_goes_in(data):
    # the minimap is drawn by the local app only: no outline, point or coordinate reaches the hosted copy
    text = json.dumps(data)
    assert not any(f'"{k}"' in text for k in ("points", "path", "spawns", "positions", "plant_x", "fk_x"))
    assert "minimap" not in open(static.__file__, encoding="utf-8").read()


def test_the_pages_load_their_data_before_the_app(data, tmp_path):
    out = static.build(tmp_path / "site", {**data, "timer": "t"}, {"run_at": "r"})
    page = (out / "index.html").read_text(encoding="utf-8")
    assert page.index("static/data.js") < page.index("static/app.js")
    assert (out / "static" / "data.js").read_text(encoding="utf-8").startswith("window.PROVEIT_STATIC = {")
    assert "chips and SQL edits need a local copy" in page and 'href="eval.html"' in page
    ev = (out / "eval.html").read_text(encoding="utf-8")
    assert ev.index("static/eval-data.js") < ev.index("static/eval.js")
    assert sorted(p.name for p in out.rglob("*") if p.is_file()) == [
        "app.css", "app.js", "data.js", "eval-data.js", "eval.html", "eval.js", "index.html"]


def test_cards_must_equal_the_proof_run(data):
    proof = {"cards": [{"id": c["id"], "line": c["line"], "stamp": c["stamp"], "x": c.get("x"), "n": c.get("n"),
                        "base_x": c.get("base_x"), "base_n": c.get("base_n"),
                        "counted": [{"map": r["map"], "round": r.get("round_num"), "hit": bool(r["hit"])}
                                    for r in c.get("rounds", [])]} for c in data["cards"]]}
    assert static.differences(data["cards"], proof) == []
    proof["cards"][0]["x"] += 1
    proof["cards"][1]["counted"] = proof["cards"][1]["counted"][1:]
    assert len(static.differences(data["cards"], proof)) == 2
    assert static.differences(data["cards"][:1], proof) == ["1 cards, the proof run has 3"]
