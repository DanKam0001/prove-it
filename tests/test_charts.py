"""The binned map chart the hosted copy and the live paste box show: cells and counts, never a position."""
import json
import re

import pytest

import synth
from proveit import app as app_mod
from proveit import charts, engine, minimap, public, static

RECON = {"kind": "cast", "abilities": ["recon-bolt"], "agent": "sova", "to_s": 20}


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    return synth.build(tmp_path_factory.mktemp("store") / "rounds.sqlite")


@pytest.fixture
def con(store):
    c = engine.connect(store)
    yield c
    c.close()


@pytest.fixture
def live(store, tmp_path, monkeypatch):
    connect = engine.connect
    monkeypatch.setattr(engine, "connect", lambda path=store: connect(path))
    monkeypatch.setattr(app_mod, "DB_PATH", store)
    monkeypatch.setattr(app_mod, "_NAMES", None)
    monkeypatch.setattr(app_mod, "RUNS_DIR", tmp_path / "runs")


def card(measure, n=48, **kw):
    r = {"team": "Alpha", "unit": "round", "side": "attack", "measure": measure,
         "claim": {"op": "at_least", "q": "usually"}}
    r.update(kw)
    return {"n": n, "reading": r}


def test_only_utility_and_operator_claims_get_a_chart():
    assert charts.wanted(card(RECON)) and charts.wanted(card({"kind": "first_kill"}))
    assert charts.wanted(card({"kind": "fk_weapon", "weapon": "operator"}))
    assert not charts.wanted(card({"kind": "site", "site": "B"}))  # plants: the strip already shows the site
    assert not charts.wanted(card({"kind": "map_win"}, unit="map"))
    assert not charts.wanted(card(RECON, n=0)) and not charts.wanted({"n": 5})


def test_a_cast_chart_shades_the_cell_where_the_claim_held(con):
    m = minimap.minimap(con, card(RECON)["reading"])
    chart = charts.for_card(card(RECON, n=36), con)
    assert (chart["map"], chart["held"], chart["rounds"]) == ("haven", 18, 36)
    (x, y) = {tuple(p[:2]) for p in m["maps"][0]["points"] if p[2]}.pop()
    size = max(m["maps"][0]["w"], m["maps"][0]["h"]) / charts.GRID
    hot = re.findall(r'<rect x="(\d+)" y="(\d+)" width="\d+" height="\d+" class="hc"', chart["svg"])
    assert hot == [(str(int(x // size) * charts.PX), str(int(y // size) * charts.PX))]
    assert "18 casts in the 36 rounds counted" in chart["note"] and "not where it landed" in chart["note"]


def test_a_chart_carries_cells_not_positions(con):
    chart = charts.for_card(card({"kind": "first_kill"}), con)
    assert set(chart) == {"map", "svg", "held", "rounds", "note"}
    svg = chart["svg"]
    assert "<path" not in svg and "<circle" not in svg
    nums = [float(v) for v in re.findall(r' (?:x|y|width|height)="([\d.]+)"', svg)]
    assert nums and all(round(v % charts.PX, 3) in (0, charts.PX / 2, round(charts.PX * 0.8, 3)) for v in nums)  # cells, labels
    text = json.dumps(chart)
    assert not any(f'"{k}"' in text for k in ("points", "path", "spawns", "positions")) and "minimap" not in text


def test_the_proof_run_records_the_charts_counts(con):
    chart = charts.for_card(card({"kind": "first_kill"}), con)
    assert charts.counts(chart) == {"map": "haven", "held": chart["held"], "rounds": 48}
    assert charts.counts(None) is None


def test_the_hosted_build_adds_charts_and_checks_them_against_the_proof(live):
    data = static.payload("# Alpha\n- They go B on attack.\n- Their Sova recons early on attack.")
    site, recon = data["cards"]
    assert "chart" not in site and recon["chart"]["held"] == 18
    proof = {"cards": [{"id": c["id"], "line": c["line"], "stamp": c["stamp"], "x": c.get("x"), "n": c.get("n"),
                        "base_x": c.get("base_x"), "base_n": c.get("base_n"), "chart": charts.counts(c.get("chart")),
                        "counted": [{"map": r["map"], "round": r.get("round_num"), "hit": bool(r["hit"])}
                                    for r in c.get("rounds", [])]} for c in data["cards"]]}
    assert static.differences(data["cards"], proof) == []
    proof["cards"][1]["chart"]["held"] += 1
    assert len(static.differences(data["cards"], proof)) == 1


def test_the_live_box_sends_at_most_charts_max_charts(live, monkeypatch):
    monkeypatch.setattr(public, "CHARTS_MAX", 2)
    text = "\n".join(["Alpha's Sova recons early on attack.", "Alpha get the first kill on attack.",
                      "Alpha usually get first blood on attack.", "Alpha go B on attack."])
    cards = public.check(text)["cards"]
    assert [bool(c.get("chart")) for c in cards] == [True, True, False, False]
