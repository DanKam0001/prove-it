"""The self-scout: a rival's notes on your own team, with every call worded as what that rival can read about you."""
import json
import re
from pathlib import Path

import pytest

import synth
from proveit import app as app_mod
from proveit import deploy, describe, engine, proof, stamps, static
from proveit.rules import load_rules

WEB = Path(static.__file__).with_name("web")
DOC = "# Alpha\n- They go B on attack.\n- They are strong on Haven."
SELF = "# Alpha\n- Their Sova recons early on attack.\n- They go A on attack.\n- They fake A then hit B."
LEADS = {
    stamps.SUPPORTED: "A rival can plan for this: ",
    stamps.CONTRADICTED: "A rival who plans for this is wrong about you: ",
    stamps.NOT_A_TELL: "No read for a rival: ",
    stamps.STALE: "Your last 90 days changed it: ",
    stamps.TOO_FEW: "Too close for a rival to read: ",
    stamps.CANT: "Check your own VODs: ",
}


def _verdict(stamp: str, **kw) -> dict:
    v = {"stamp": stamp, "x": 30, "n": 40, "rate": 0.75, "lo": 0.63, "hi": 0.84, "base": 0.5, "base_x": 500,
         "base_n": 1000, "target": 0.5, "unit": "round"}
    return {**v, **kw}


READING = {"team": "Alpha", "measure": {"kind": "win"}, "claim": {"op": "at_least", "q": "usually"}}
CASES = {
    stamps.SUPPORTED: _verdict(stamps.SUPPORTED),
    stamps.CONTRADICTED: _verdict(stamps.CONTRADICTED, x=10, rate=0.25, lo=0.15, hi=0.38),
    stamps.NOT_A_TELL: _verdict(stamps.NOT_A_TELL, base=0.7, base_x=700),
    stamps.STALE: _verdict(stamps.STALE, recent={"x": 2, "n": 10, "since": "2025-03-01",
                                                  "stamp": stamps.CONTRADICTED}),
    stamps.TOO_FEW: _verdict(stamps.TOO_FEW, x=22, rate=0.55, lo=0.42, hi=0.67),
    stamps.CANT: {"stamp": stamps.CANT, "what": "fakes", "reason": "not in the data"},
}


@pytest.mark.parametrize("stamp", list(CASES))
def test_each_call_has_a_self_scout_wording_with_the_same_numbers(stamp):
    rules = load_rules()
    coach = describe.prepare(READING, CASES[stamp], rules)
    mine = describe.prepare(READING, CASES[stamp], rules, you=True)
    assert mine.startswith(LEADS[stamp]) and mine != coach
    assert re.findall(r"\d+(?:%| of \d+)", mine)[:2] == re.findall(r"\d+(?:%| of \d+)", coach)[:2]
    assert "plan for it as for any team" not in mine and "Plan for it" not in mine


def test_too_few_rounds_for_a_rival_to_read():
    mine = describe.prepare(READING, _verdict(stamps.TOO_FEW, x=3, n=5), load_rules(), you=True)
    assert mine == "Too few rounds for a rival to read: 5, a verdict needs 8."


def test_the_page_self_doc_is_the_proof_runs():
    js = (WEB / "app.js").read_text(encoding="utf-8")
    block = re.search(r"const SELF = \[(.*?)\]\.join", js, re.S).group(1)
    lines = re.findall(r'"((?:[^"\\]|\\.)*)"', block)
    assert "\n".join(lines) + "\n" == proof.SELF_DOC
    page = (WEB / "index.html").read_text(encoding="utf-8")
    assert 'id="self-scout"' in page and 'id="self-view"' in page


@pytest.fixture
def store(tmp_path_factory, monkeypatch):
    path = synth.build(tmp_path_factory.mktemp("store") / "rounds.sqlite")
    connect = engine.connect
    monkeypatch.setattr(engine, "connect", lambda p=path: connect(p))
    monkeypatch.setattr(app_mod, "DB_PATH", path)
    monkeypatch.setattr(app_mod, "_NAMES", None)
    return path


def test_every_card_carries_both_wordings(store):
    res = app_mod.check_text(SELF)
    assert len(res["cards"]) == 3
    for c in res["cards"]:
        assert c["prepare"] and c["self_prepare"].startswith(LEADS[c["stamp"]])


def test_the_hosted_copy_carries_the_self_scout_and_the_upload_check_covers_it(store, tmp_path):
    data = static.payload(DOC, SELF)
    assert data["self"]["doc"] == SELF and len(data["self"]["cards"]) == 3
    for c in data["self"]["cards"]:
        assert set(c) <= set(static.CARD_KEYS) | {"recent", "rounds"} and "self_prepare" in c
    data["timer"] = "Checked 2 claims in 40 ms · proof run 2026-12-07T14:40:25+00:00"
    data["self"]["timer"] = "3 claims · frozen proof run 2026-12-07T14:40:25+00:00"
    site = static.build(tmp_path / "site", data, {"run_at": "2026-12-07T14:40:25+00:00"})
    mine = data["self"]["cards"]
    ref = {"cards": [{"id": c["id"], "line": c["line"], "stamp": c["stamp"], "x": c.get("x"), "n": c.get("n"),
                      "base_x": c.get("base_x"), "base_n": c.get("base_n"),
                      "chart": {k: c["chart"][k] for k in ("map", "held", "rounds")} if c.get("chart") else None,
                      "counted": [{"map": r["map"], "round": r.get("round_num"), "hit": bool(r["hit"])}
                                  for r in c.get("rounds", [])]} for c in mine]}
    assert deploy.check_site(site, None, ref) == []
    ref["cards"][1]["x"] += 1
    assert deploy.check_site(site, None, ref) == [
        f"self-scout {mine[1]['id']}: x {mine[1]['x']!r} here, {ref['cards'][1]['x']!r} in the proof run"]

    path = site / "static" / "data.js"
    js = deploy._load_js(path, "PROVEIT_STATIC")
    js["self"]["cards"][0]["series_id"] = "x"
    js["self"]["cards"][1]["line"] = "Seen on 2025-06-09"
    path.write_text("window.PROVEIT_STATIC = " + json.dumps(js) + ";\n", encoding="utf-8")
    problems = deploy.check_site(site)
    assert any("keys the builder does not keep: ['series_id']" in p for p in problems)
    assert any("a date" in p for p in problems)


def test_the_proof_summary_shows_the_self_scout():
    me = {"doc": "# Cloud9\n- They go B on attack.\n", "calls": ["WRONG"],
          "self_prepare": ["A rival who plans for this is wrong about you: planted B in 129 of 364 rounds (35%)."],
          "cards": [{"line": "They go B on attack.", "x": 129, "n": 364}]}
    rows = proof.self_rows(me)
    assert rows[0] == "## Self-scout: a rival's notes on Cloud9 (self_scout.json)"
    assert "| They go B on attack. | WRONG | 129 of 364 | A rival who plans for this is wrong about you:" in "\n".join(rows)
