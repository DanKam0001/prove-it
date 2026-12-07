"""The minimap on the made-up store: the outline comes from the store's own positions, the points are the card's
rounds."""
import json

import pytest

import synth
from proveit import engine, minimap


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    path = synth.build(tmp_path_factory.mktemp("store") / "rounds.sqlite")
    c = engine.connect(path)
    yield c
    c.close()


def reading(**kw):
    r = {"team": "Alpha", "unit": "round", "measure": {"kind": "win"}, "claim": {"op": "at_least", "q": "usually"}}
    r.update(kw)
    return r


def frames(con):
    return {r[0]: json.loads(r[1]) for r in con.execute("SELECT map, frame FROM map_frames")}


def test_derive_stores_one_frame_per_map(con):
    got = frames(con)
    assert sorted(got) == ["haven", "lotus"]
    haven, lotus = got["haven"], got["lotus"]
    # killer and victim of every lattice kill in 4 games, and Omen's 6 buy-phase smokes
    assert haven["positions"] == 4 * 2 * len(synth.LATTICE) + 6 and haven["path"]
    assert haven["spawns"]["attack"][1] > haven["spawns"]["defense"][1]  # the attackers are drawn at the bottom
    assert all(0 <= x <= haven["w"] and 0 <= y <= haven["h"] for _, x, y in haven["sites"])
    # lotus has no kill or cast with a position: no floor and no turn, but its sites are still placed
    assert (lotus["positions"], lotus["path"], lotus["spawns"]) == (0, "", {})
    assert [s[0] for s in lotus["sites"]] == ["A", "B", "C"]


def test_plants_are_the_counted_rounds(con):
    out = minimap.minimap(con, reading(side="attack", measure={"kind": "site", "site": "B"}))
    (m,) = out["maps"]
    assert (out["n"], out["placed"], m["rounds"], m["placed"], len(m["points"])) == (48, 48, 48, 48, 48)
    sites = {k: (x, y) for k, x, y in m["sites"]}
    assert {tuple(p[:2]) for p in m["points"] if p[2]} == {sites["B"]}
    assert {tuple(p[:2]) for p in m["points"] if not p[2]} == {sites["A"]}
    assert sum(p[2] for p in m["points"]) == 32 and m["points"][-1][2] == 1  # the claim's rounds are drawn last


def test_first_duel_is_where_the_teams_player_stood(con):
    out = minimap.minimap(con, reading(side="attack", measure={"kind": "first_kill"}))
    (m,) = out["maps"]
    f = frames(con)["haven"]
    assert {tuple(p[:2]) for p in m["points"] if p[2]} == {minimap.place(f, *synth.FIRST_KILLER)}
    assert {tuple(p[:2]) for p in m["points"] if not p[2]} == {minimap.place(f, *synth.FIRST_VICTIM)}
    assert out["placed"] == out["n"] == 48


def test_casts_are_the_ones_that_made_the_claim_hold(con):
    recon = {"kind": "cast", "abilities": ["recon-bolt"], "agent": "sova", "to_s": 20}
    out = minimap.minimap(con, reading(side="attack", measure=recon))
    (m,) = out["maps"]
    assert (out["n"], out["placed"], len(m["points"])) == (36, 18, 18)
    assert {tuple(p) for p in m["points"]} == {(*minimap.place(frames(con)["haven"], *synth.CAST_AT["recon-bolt"]), 1)}
    assert "not where it landed" in out["what"]


def test_a_store_without_map_frames_builds_them_live(con):
    assert minimap.frame(con, "haven") == frames(con)["haven"]


def test_what_cannot_be_drawn_says_why(con):
    out = minimap.minimap(con, reading(unit="map", measure={"kind": "map_win"}))
    assert (out["why"], out["maps"]) == ("A claim about whole maps has no positions to draw.", [])
    out = minimap.minimap(con, reading(), sql="SELECT team, played_on, series_id, game_id, round_num, won AS hit "
                                              "FROM team_rounds")
    assert "grid_round" in out["why"] and out["maps"] == []
    assert minimap.minimap(con, reading(opponent="Nobody"))["why"].startswith("No rounds were counted")
