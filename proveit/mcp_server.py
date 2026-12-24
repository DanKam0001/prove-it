"""Prove It as an MCP server (stdio), so an assistant in the IDE can check a scouting line while you write it.

    python -m proveit.mcp_server

Tools: list_fields, check_claim, count_rounds, run_sql. Every answer is a count, a rate or a stamp, never a round
row: the data licence lets a model see claim text and the field list, not the data. run_sql therefore returns counts
per group, reads only team_rounds, team_maps and team_pool, and refuses to group by anything that names a single round.
"""
from __future__ import annotations

import sqlite3

from mcp.server import MCPServer

from . import engine, vocab

TEAM_TABLES = ("team_rounds", "team_maps", "team_pool")
# Columns a run_sql answer may be grouped by. Series, game, date and round number are left out: grouped by those,
# a "count" would be the round table itself.
GROUP_COLUMNS = ("league", "event", "team", "opponent", "map", "side", "half", "round_type", "buy", "opp_buy", "won",
                 "pistol_won", "post_pistol_won", "planted", "site", "plant_time", "win_type", "first_kill",
                 "first_death", "first_kill_weapon", "duelists", "initiators", "controllers", "sentinels", "winning")
MAX_GROUP_COLUMNS = 3
MAX_GROUPS = 200
FILTERS = ("side", "map", "half", "round_type", "buy", "opp_buy", "opponent", "league")

server = MCPServer(
    name="prove-it",
    instructions="Check a coach's scouting line against real GRID rounds. Answers are counts, rates and stamps "
                 "(SUPPORTED, CONTRADICTED, TOO FEW ROUNDS, CAN'T OBSERVE, TRUE BUT NOT A TELL, STALE). "
                 "Start with list_fields to see what can be counted.")


def _team_tables_only(action, arg1, arg2, dbname, source):
    if action == sqlite3.SQLITE_READ and arg1 not in TEAM_TABLES:
        return sqlite3.SQLITE_DENY
    return engine._authorizer(action)


def _connect() -> sqlite3.Connection:
    con = engine.connect()
    con.set_authorizer(_team_tables_only)
    return con


@server.tool()
def list_fields() -> dict:
    """The fields a claim can use (sides, maps, round types, buys, measures, quantifier words) and their values."""
    return vocab.field_list()


@server.tool()
def check_claim(text: str) -> dict:
    """Check one or more scouting lines (a heading line '# Team' sets the team for 'They ...' lines).

    Returns one card per claim: stamp, x of n, rate, 90% interval, the league base rate and the SQL that counted it.
    """
    from .app import check_text

    res = check_text(text)
    for c in res.get("cards", []):
        c.pop("rounds", None)  # the round strip stays on the local sheet
    return res


@server.tool()
def count_rounds(team: str, side: str = "", map: str = "", half: int = 0, round_type: str = "", buy: str = "",
                 opp_buy: str = "", opponent: str = "", league: str = "") -> dict:
    """Rounds a team played and won, with optional filters (values as in list_fields). Team names as in the data."""
    args = {"side": side, "map": map.lower(), "half": half, "round_type": round_type, "buy": buy, "opp_buy": opp_buy,
            "opponent": opponent, "league": league}
    where, params = ["team = ?"], [team]
    for k in FILTERS:
        if args[k]:
            where.append(f"{k} = ?")
            params.append(args[k])
    try:
        con = _connect()
        try:
            n, won = engine.run(con, f"SELECT count(*), coalesce(sum(won), 0) FROM team_rounds WHERE "
                                     f"{' AND '.join(where)}", params)[0]
        finally:
            con.close()
    except engine.DataError as e:
        return {"error": str(e)}
    out = {"team": team, "filters": {k: v for k, v in args.items() if v}, "rounds": n, "won": won,
           "win_rate": round(won / n, 3) if n else None}
    if not n:
        out["note"] = "no rounds: check the team name and filter values with list_fields"
    return out


@server.tool()
def run_sql(sql: str, group_by: list[str] | None = None) -> dict:
    """Count the rows of a SELECT over team_rounds, team_maps or team_pool, grouped by up to 3 columns.

    The query's rows are never returned, only n per group (and x = rows with hit != 0 when the query has a `hit`
    column, as the claim SQL on each card does). Allowed group columns: league, event, team, opponent, map, side,
    half, round_type, buy, opp_buy, won, pistol_won, post_pistol_won, planted, site, plant_time, win_type,
    first_kill, first_death, first_kill_weapon, duelists, initiators, controllers, sentinels, winning.
    """
    groups = list(group_by or [])
    bad = [g for g in groups if g not in GROUP_COLUMNS]
    if bad:
        return {"error": f"cannot group by {', '.join(bad)}; allowed: {', '.join(GROUP_COLUMNS)}"}
    if len(groups) > MAX_GROUP_COLUMNS:
        return {"error": f"group by at most {MAX_GROUP_COLUMNS} columns"}
    try:
        inner = engine.clean_user_sql(sql)
        con = _connect()
        try:
            try:
                cols = [d[0] for d in con.execute(f"SELECT * FROM (\n{inner}\n) LIMIT 0").description]
            except sqlite3.DatabaseError as e:
                if "prohibited" in str(e) or "not authorized" in str(e):
                    raise engine.DataError(f"only {' and '.join(TEAM_TABLES)} can be read here") from None
                raise engine.DataError(f"query failed: {e}") from None
            missing = [g for g in groups if g not in cols]
            if missing:
                raise engine.DataError(f"the query has no column {', '.join(missing)}")
            sel = ", ".join(groups + ["count(*) AS n"] + (["sum(hit != 0) AS x"] if "hit" in cols else []))
            q = f"SELECT {sel} FROM (\n{inner}\n)"
            if groups:
                q += f" GROUP BY {', '.join(groups)} ORDER BY n DESC LIMIT {MAX_GROUPS + 1}"
            rows = [dict(r) for r in engine.run(con, q)]
        finally:
            con.close()
    except engine.DataError as e:
        return {"error": str(e)}
    out = {"group_by": groups, "groups": rows[:MAX_GROUPS]}
    if len(rows) > MAX_GROUPS:
        out["note"] = f"first {MAX_GROUPS} groups by n"
    return out


def main() -> int:
    server.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
