import sqlite3

import pytest

from proveit import app, engine, mcp_server, minimap, proof, static


def pool_connection():
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.executescript("""
        CREATE TABLE team_rounds (team TEXT, played_on TEXT);
        INSERT INTO team_rounds VALUES ('Alpha', '2025-06-01'), ('Bravo', '2025-06-01');
        CREATE TABLE team_pool (team TEXT, league TEXT, map TEXT, games INTEGER, maps_won INTEGER,
                                maps_lost INTEGER, winning INTEGER, played_on TEXT, series_id TEXT, game_id TEXT);
        INSERT INTO team_pool VALUES
            ('Alpha', 'League', 'haven', 3, 2, 1, 1, '2025-05-01', 's1', 'g1'),
            ('Alpha', 'League', 'lotus', 2, 1, 1, 0, '2025-06-01', 's2', 'g2'),
            ('Bravo', 'League', 'haven', 2, 0, 2, 0, '2025-06-01', 's3', 'g3'),
            ('Bravo', 'Other', 'lotus', 2, 2, 0, 1, '2025-06-01', 's4', 'g4');
    """)
    return con


@pytest.fixture
def con():
    c = pool_connection()
    yield c
    c.close()


def reading(**kwargs):
    return {"team": "Alpha", "unit": "pool", "measure": {"kind": "map_pool"},
            "claim": {"op": "above_league"}, **kwargs}


def test_pool_counts_base_tiles_and_ignores_round_conditions(con):
    r = reading(side="attack", half=1, round_type="pistol", after="pistol_win", buy=["eco"],
                opp_buy=["full"], opponent="Bravo", planted=True)
    v = engine.check(con, r)
    assert (v["x"], v["n"], v["base_x"], v["base_n"]) == (1, 2, 1, 3)
    assert [(t["map"], t["league"], t["maps_won"], t["maps_lost"], t["hit"]) for t in v["rounds"]] == [
        ("haven", "League", 2, 1, 1), ("lotus", "League", 1, 1, 0)]
    assert "round_num" not in v["rounds"][0]


def test_pool_card_and_minimap(con):
    card = app.card("id", "Alpha has a deep map pool", reading(), con=con)
    assert card["stamp"] != "DATA ERROR"
    assert "maps in Alpha's pool (played at least 2 times in a league)" in card["scope"]
    assert "winning record" in card["headline"]
    assert "pool maps" in card["prepare"]
    assert minimap.minimap(con, reading())["maps"] == []
    assert static.trim(card)["rounds"][0]["maps_won"] == 2
    assert "1 of 2 pool maps" in proof._card_rows([card])[2]


def test_pool_mcp_counts_only(monkeypatch):
    monkeypatch.setattr(engine, "connect", pool_connection)
    sql = "SELECT *, winning AS hit FROM team_pool"
    groups = mcp_server.run_sql(sql, ["team"])["groups"]
    assert {g["team"]: (g["n"], g["x"]) for g in groups} == {"Alpha": (2, 1), "Bravo": (2, 1)}
    assert set(mcp_server.run_sql(sql)["groups"][0]) == {"n", "x"}
    for column in ("series_id", "game_id", "round_num"):
        assert "cannot group by" in mcp_server.run_sql(sql, [column])["error"]