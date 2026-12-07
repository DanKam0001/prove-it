"""The MCP tools on the synthetic store: counts, rates and stamps out, never a round row."""
import asyncio

import pytest

import synth
from proveit import app as app_mod
from proveit import engine, mcp_server


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    return synth.build(tmp_path_factory.mktemp("store") / "rounds.sqlite")


@pytest.fixture(autouse=True)
def on_synth(store, tmp_path, monkeypatch):
    connect = engine.connect
    monkeypatch.setattr(engine, "connect", lambda path=store: connect(path))
    monkeypatch.setattr(app_mod, "_NAMES", None)
    monkeypatch.setattr(app_mod, "RUNS_DIR", tmp_path / "runs")


def test_the_four_tools():
    names = {t.name for t in asyncio.run(mcp_server.server.list_tools())}
    assert names == {"list_fields", "check_claim", "count_rounds", "run_sql"}


def test_check_claim_gives_cards_without_rounds():
    res = mcp_server.check_claim("Alpha go B on attack.\nAlpha lurk a lot")
    assert [c["stamp"] for c in res["cards"]] == ["TRUE BUT NOT A TELL", "CAN'T OBSERVE"]
    assert (res["cards"][0]["x"], res["cards"][0]["n"]) == (32, 48)
    assert all("rounds" not in c for c in res["cards"])


def test_count_rounds_matches_the_claim_sql():
    out = mcp_server.count_rounds("Alpha", side="attack")
    con = engine.connect()
    n, won = con.execute("SELECT count(*), sum(won) FROM team_rounds WHERE team = 'Alpha' AND side = 'attack'").fetchone()
    con.close()
    assert (out["rounds"], out["won"]) == (n, won) and n > 0
    assert mcp_server.count_rounds("Nobody")["rounds"] == 0


def test_run_sql_counts_groups_only():
    sql = "SELECT *, site = 'B' AS hit FROM team_rounds WHERE side = 'attack' AND planted = 1"
    out = mcp_server.run_sql(sql, ["team"])
    alpha = next(g for g in out["groups"] if g["team"] == "Alpha")
    assert (alpha["x"], alpha["n"]) == (32, 48) and set(alpha) == {"team", "n", "x"}
    assert set(mcp_server.run_sql(sql)["groups"][0]) == {"n", "x"}


def test_run_sql_refuses_rows_and_other_tables():
    assert "cannot group by" in mcp_server.run_sql("SELECT * FROM team_rounds", ["round_num"])["error"]
    assert "cannot group by" in mcp_server.run_sql("SELECT * FROM team_rounds", ["series_id"])["error"]
    assert "only team_rounds and team_maps" in mcp_server.run_sql("SELECT * FROM round_players")["error"]
    assert "SELECT" in mcp_server.run_sql("DELETE FROM team_rounds")["error"]
    assert "at most" in mcp_server.run_sql("SELECT * FROM team_rounds", ["team", "map", "side", "half"])["error"]
