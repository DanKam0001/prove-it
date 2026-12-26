"""The forward test: verdicts frozen on earlier rounds only, then scored on the next series. Synthetic store only."""
import json

import pytest

import synth
from proveit import engine, forward, stamps
from proveit.rules import load_rules

RULES = load_rules()
GO_B = {"observable": True, "team": "Alpha", "side": "attack", "planted": True, "unit": "round",
        "measure": {"kind": "site", "site": "B"}, "claim": {"op": "at_least", "q": "usually"}}


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    c = engine.connect(synth.build(tmp_path_factory.mktemp("store") / "rounds.sqlite"))
    yield c
    c.close()


def test_the_engine_can_give_the_verdict_as_it_stood_on_a_day(con):
    then = engine.check(con, GO_B, before="2025-04-01")  # only s1: Alpha plants B on 8 of its 12 attack rounds
    assert (then["x"], then["n"], then["stamp"]) == (8, 12, stamps.TOO_FEW)
    assert {r["played_on"] for r in then["rounds"]} == {"2025-03-01"}
    now, later = engine.check(con, GO_B), engine.check(con, GO_B, before="2099-01-01")
    assert (now["x"], now["n"], now["stamp"], now["base"]) == (later["x"], later["n"], later["stamp"], later["base"])
    assert now["n"] == 48


def test_the_fast_path_gives_exactly_what_the_engine_gives_before_each_day(con):
    team_days = forward._team_days(con)
    compared = 0
    for line, reading in forward.sheet_readings(con):
        lt = forward._Line(con, reading, team_days, RULES)
        for team in ("Alpha", "Bravo", "Delta"):
            days = [d for d, _, _ in lt.series(team)] + ["2025-01-01", "2099-01-01"]
            for day in days:
                fast = lt.frozen(team, day)
                slow = engine.check(con, {**reading, "team": team}, rules=RULES, before=day)
                assert (fast["stamp"], fast["x"], fast["n"]) == (slow["stamp"], slow["x"], slow["n"]), (line, team, day)
                assert fast["base"] == pytest.approx(slow["base"]) if slow["base"] is not None else fast["base"] is None
                compared += 1
    assert compared > 100


@pytest.mark.parametrize("claim,x,n,base,want", [
    ({"op": "at_least", "q": "usually"}, 1, 2, None, True),
    ({"op": "at_least", "q": "always"}, 4, 5, None, False),
    ({"op": "at_most", "q": "rarely"}, 1, 4, None, False),
    ({"op": "at_most", "q": "rarely"}, 1, 5, None, True),
    ({"op": "above_league"}, 1, 2, 0.5, False),
    ({"op": "below_league"}, 1, 3, 0.5, True),
    ({"op": "above_league"}, 1, 2, None, None),
    ({"op": "about", "value": 0.48}, 1, 2, 0.5, None),
    ({"op": "at_least", "q": "usually"}, 0, 0, None, None),
])
def test_a_line_held_when_the_next_series_is_on_its_own_side(claim, x, n, base, want):
    assert forward.held(claim, x, n, base, RULES) is want


def test_the_sheet_walks_forward_series_by_series(con):
    out = forward.run_sheet(con, RULES)
    go_b = next(p for p in out["per_line"] if p["line"] == "They go B on attack.")
    lt = forward._Line(con, forward.sheet_readings(con)[1][1], forward._team_days(con), RULES)
    alpha = lt.series("Alpha")
    assert [(sx, sn) for _, sx, sn in alpha] == [(8, 12)] * 4  # s1-s4: 8 B plants in 12 attack rounds each
    assert go_b["raw"]["lines"] == sum(len(lt.series(t)) for t in lt.teams) == 4 + 6  # and Delta, Echo in GC
    # frozen before s4 on 24 of 36: the whole interval is above one half, but so is the league (Alpha alone plants)
    assert lt.frozen("Alpha", "2025-06-01")["call"] == stamps.EVERY_TEAM
    assert out["raw"]["lines"] == out["checks"] == sum(t["lines"] for t in out["by_call"].values())
    assert all(0 <= t["same_lines"] <= 1 for t in out["by_call"].values())


def test_only_counts_leave_the_forward_test(con, monkeypatch):
    monkeypatch.setattr(forward, "public_items", lambda: [])
    text = json.dumps(forward.run(con))
    assert "2025-" not in text and '"s1"' not in text and "g1" not in text and "series_id" not in text


def test_a_published_line_is_frozen_on_its_day_and_scored_on_the_next_series(con, monkeypatch):
    items = [{"id": "p1", "source": "public", "published": "2025-03-15", "text": "Alpha go B on attack.",
              "hand": [GO_B, {**GO_B, "claim": {"op": "about", "value": 0.67}}, {"observable": False}]}]
    monkeypatch.setattr(forward, "public_items", lambda: items)
    out = forward.run_public(con, RULES)
    assert out["lines"] == [{"id": "p1", "line": "Alpha go B on attack.", "team": "Alpha", "published": "2025-03-15",
                             "call": stamps.CANT_TELL, "x": 8, "n": 12, "next_x": 8, "next_n": 12, "held": True}]
    assert out["skipped"] == {"quoted percentage or map pool": 1, "not in the data": 1, "no later series": 0}
    assert out["raw"] == {"lines": 1, "held": 1, "share": 1.0}


def test_the_headline_says_what_held():
    part = {"raw": {"lines": 10, "held": 4},
            "by_call": {stamps.PLAN: {"lines": 4, "held": 3, "same_lines": 0.6}, stamps.WRONG: {"lines": 2, "held": 0}}}
    assert forward.headline(part) == ("3 of 4 PLAN FOR IT lines held next series (75%; the same lines on any team "
                                      "held 60%); raw hunches held 4 of 10 (40%); lines called WRONG held 0 of 2 (0%)")


def test_the_proof_summary_shows_the_forward_test(con, monkeypatch):
    from proveit import proof
    monkeypatch.setattr(forward, "public_items", lambda: [])
    rows = proof.forward_rows(forward.run(con))
    text = "\n".join(rows)
    assert rows[0] == "## Forward test: did the calls hold next series? (forward.json)"
    assert "| They go B on attack. |" in text and "PLAN FOR IT lines held next series" in text
    assert "2025-" not in text


def test_the_page_banner_quotes_the_plan_for_it_count():
    fwd = {"sheet": {"by_call": {stamps.PLAN: {"lines": 2258, "held": 1685, "same_lines": 0.64}}}}
    assert forward.banner(fwd) == ("Tested forward: called before each series, 75% of PLAN FOR IT lines (1,685 of "
                                   "2,258) held in the next one, against 64% for the same lines across all teams.")
