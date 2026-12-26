"""Check one reading of a claim against the round store.

A reading (the parser's chips) becomes one SQL query over every team: the rounds the claim is about, with a `hit`
column that is 1 when the claim held. The engine runs that query for the named team (the verdict), for every team in
the team's leagues (the base rate) and for the team's recent window (STALE). Editing the SQL reruns all three.
"""
from __future__ import annotations

import re
import sqlite3
import time
from datetime import date, timedelta
from pathlib import Path

from . import stamps
from .config import DB_PATH, SQL_TIME_LIMIT_S
from .rules import Rules, load_rules

AFTER_SQL = {
    "pistol_win": "pistol_won = 1",
    "pistol_loss": "pistol_won = 0",
    "pistol_and_post_pistol_win": "pistol_won = 1 AND post_pistol_won = 1",
    "round_win": "prev_won = 1",
    "round_loss": "prev_won = 0",
    "eco": "prev_buy = 'eco'",
}
ROLE_COLUMN = {"duelist": "duelists", "initiator": "initiators", "controller": "controllers", "sentinel": "sentinels"}
STRIP_COLUMNS = ("series_id", "game_id", "played_on", "map", "round_num", "site", "buy", "won", "hit", "opponent")
POOL_STRIP_COLUMNS = STRIP_COLUMNS + ("league", "maps_won", "maps_lost")


class DataError(Exception):
    """The store is missing or a query failed; shown as the 'data error' refusal, never as a stack trace."""


def lit(v) -> str:
    if isinstance(v, bool):
        return str(int(v))
    if isinstance(v, (int, float)):
        return repr(v)
    return "'" + str(v).replace("'", "''") + "'"


def _in(col: str, values: list[str]) -> str:
    if len(values) == 1:
        return f"{col} = {lit(values[0])}"
    return f"{col} IN ({', '.join(lit(v) for v in values)})"


def hit_sql(measure: dict) -> str:
    k = measure["kind"]
    if k in ("win", "map_win"):
        return "won"
    if k == "map_pool":
        return "winning"
    if k == "plant":
        return "planted"
    if k == "site":
        return f"site = {lit(measure['site'])}"
    if k in ("first_kill", "first_death"):
        return k
    if k == "fk_weapon":
        return f"first_kill_weapon = {lit(measure['weapon'])}"
    if k == "has_weapon" and measure.get("agent"):
        return ("EXISTS (SELECT 1 FROM round_players p WHERE p.game_id = team_rounds.game_id"
                " AND p.round_num = team_rounds.grid_round AND p.team_id = team_rounds.team_id"
                f" AND p.agent = {lit(measure['agent'])}"
                f" AND instr(',' || p.weapons || ',', {lit(',' + measure['weapon'] + ',')}) > 0)")
    if k == "has_weapon":
        return f"instr(weapons, {lit(',' + measure['weapon'] + ',')}) > 0"
    if k == "cast":
        return f"EXISTS (SELECT 1 FROM casts c WHERE {cast_match(measure)})"
    if k == "plant_time":
        return f"plant_time = {lit(measure['window'])}"
    if k in ("buy", "opp_buy"):
        return _in(k, measure["buy"])
    if k == "agents":
        return " AND ".join(f"instr(agents, {lit(',' + a + ',')}) > 0" for a in measure["all"])
    if k == "role_count":
        col = ROLE_COLUMN[measure["role"]]
        lo, hi = measure.get("min"), measure.get("max")
        if lo is not None and hi is not None:
            return f"{col} = {lo}" if lo == hi else f"{col} BETWEEN {lo} AND {hi}"
        return f"{col} >= {lo}" if lo is not None else f"{col} <= {hi}"
    raise ValueError(f"unknown measure {k}")


def cast_match(measure: dict) -> str:
    """The casts (alias c) that make a cast claim hold in a team_rounds row."""
    cond = ["c.game_id = team_rounds.game_id", "c.round_num = team_rounds.grid_round",
            "c.team_id = team_rounds.team_id", _in("c.ability", measure["abilities"])]
    if measure.get("to_s") is not None:
        cond.append(f"c.t_s < {lit(measure['to_s'])}")
    if measure.get("after_plant"):
        cond.append("c.t_s >= team_rounds.plant_s")
    return " AND ".join(cond)


def build_sql(r: dict) -> str:
    """The claim as one query over every team. The team and league are applied around it."""
    unit = r.get("unit", "round")
    where = []
    if unit != "pool" and r.get("opponent"):
        where.append(f"opponent = {lit(r['opponent'])}")
    if r.get("map"):
        where.append(f"map = {lit(r['map'])}")
    if unit == "round":
        k = r["measure"]["kind"]
        side = r.get("side") or ("attack" if k in ("site", "plant_time") else None)
        if side:
            where.append(f"side = {lit(side)}")
        if r.get("half"):
            where.append(f"half = {int(r['half'])}")
        if r.get("round_type"):
            where.append(f"round_type = {lit(r['round_type'])}")
        if r.get("after"):
            where.append(AFTER_SQL[r["after"]])
        if r.get("buy"):
            where.append(_in("buy", r["buy"]))
        if r.get("opp_buy"):
            where.append(_in("opp_buy", r["opp_buy"]))
        if r.get("planted") or k in ("site", "plant_time"):
            where.append("planted = 1")
        if k == "fk_weapon":
            where.append("first_kill = 1")
        if r["measure"].get("agent"):
            where.append(f"instr(agents, {lit(',' + r['measure']['agent'] + ',')}) > 0")
        if k == "cast":
            where.append("EXISTS (SELECT 1 FROM casts c WHERE c.game_id = team_rounds.game_id)")
    table = {"round": "team_rounds", "map": "team_maps", "pool": "team_pool"}[unit]
    sql = f"SELECT *, {hit_sql(r['measure'])} AS hit\nFROM {table}"
    if where:
        sql += "\nWHERE " + "\n  AND ".join(where)
    return sql


# ---------------------------------------------------------------- running queries safely

_ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}


def _authorizer(action, *_):
    return sqlite3.SQLITE_OK if action in _ALLOWED else sqlite3.SQLITE_DENY


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    """Read-only connection that refuses anything but SELECT."""
    if not Path(path).exists():
        raise DataError(f"no round store at {path}; build it with python -m proveit.store.ingest")
    con = sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.set_authorizer(_authorizer)
    return con


def run(con: sqlite3.Connection, sql: str, params=()) -> list[sqlite3.Row]:
    deadline = time.monotonic() + SQL_TIME_LIMIT_S
    con.set_progress_handler(lambda: int(time.monotonic() > deadline), 10000)
    try:
        return con.execute(sql, params).fetchall()
    except sqlite3.Error as e:
        raise DataError(f"query failed: {e}") from None
    finally:
        con.set_progress_handler(None, 0)


def clean_user_sql(sql: str) -> str:
    s = sql.strip().rstrip(";").strip()
    if ";" in s:
        raise DataError("one SELECT statement only")
    if not re.match(r"(?is)^\s*(--[^\n]*\n\s*)*(select|with)\b", s):
        raise DataError("the query must be a SELECT")
    return s


# ---------------------------------------------------------------- the check

def known_names(con: sqlite3.Connection) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Team and player names in the store. The parser needs them; they are never written to disk."""
    teams = tuple(r[0] for r in run(con, "SELECT DISTINCT team FROM team_maps ORDER BY team"))
    players = tuple(r[0] for r in run(con, "SELECT DISTINCT player FROM round_players WHERE player IS NOT NULL "
                                           "ORDER BY player"))
    return teams, players


def latest_day(con: sqlite3.Connection, team: str, before: str | None = None) -> str | None:
    if before:
        row = run(con, "SELECT max(played_on) FROM team_rounds WHERE team = ? AND played_on < ?", (team, before))
    else:
        row = run(con, "SELECT max(played_on) FROM team_rounds WHERE team = ?", (team,))
    return row[0][0] if row else None


def counted(con: sqlite3.Connection, reading: dict, sql: str | None = None, rules: Rules | None = None,
            before: str | None = None) -> tuple[str, list[sqlite3.Row], str | None]:
    """(query, the team's counted rows, start of the recent window). Only the recent rows when the reading asks.
    `before` (YYYY-MM-DD) keeps only rounds played before that day: the verdict as it stood then."""
    rules = rules or load_rules()
    team = reading["team"]
    sql = clean_user_sql(sql) if sql else build_sql(reading)
    order = "played_on, series_id, game_id" + (", round_num" if reading.get("unit", "round") == "round" else "")
    when, args = (" AND played_on < ?", (team, before)) if before else ("", (team,))
    rows = run(con, f"SELECT * FROM ({sql}) WHERE team = ?{when} ORDER BY {order}", args)
    if rows and "hit" not in rows[0].keys():
        raise DataError("the query must return a column named hit (1 when the claim held)")
    last = latest_day(con, team, before)
    since = (date.fromisoformat(last) - timedelta(days=rules.recent_days)).isoformat() if last else None
    if reading.get("recent") and since:
        rows = [r for r in rows if r["played_on"] >= since]
    return sql, rows, since


def check(con: sqlite3.Connection, reading: dict, sql: str | None = None, rules: Rules | None = None,
          before: str | None = None) -> dict:
    """Verdict for one observable reading. `sql` replaces the built query when the user edited it. `before`
    (YYYY-MM-DD) gives the verdict as it stood that morning: only earlier rounds, for the team and the league."""
    rules = rules or load_rules()
    t0 = time.perf_counter()
    team = reading["team"]
    claim = reading["claim"]
    sql, rows, since = counted(con, reading, sql, rules, before)
    x, n = sum(int(bool(r["hit"])) for r in rows), len(rows)
    leagues = sorted({r["league"] for r in rows})
    base_x = base_n = 0
    if leagues:
        marks = ",".join("?" * len(leagues))
        when, args = (" AND played_on < ?", (*leagues, before)) if before else ("", tuple(leagues))
        b = run(con, f"SELECT COUNT(*), COALESCE(SUM(hit != 0), 0) FROM ({sql}) WHERE league IN ({marks}){when}",
                args)[0]
        base_n, base_x = b[0], b[1]
    base = base_x / base_n if base_n else None
    stamp, lo, hi, why = stamps.core(x, n, claim, base, rules)
    if reading.get("unit") == "pool":
        why = why.replace("rounds", "pool maps")
    recent = None
    if not reading.get("recent") and since:
        rrows = [r for r in rows if r["played_on"] >= since]
        rx, rn = sum(int(bool(r["hit"])) for r in rrows), len(rrows)
        rstamp = stamps.core(rx, rn, claim, base, rules)[0]
        recent = {"since": since, "x": rx, "n": rn, "stamp": rstamp,
                  "counts": rn >= rules.sample_floor and rn < n}
    final = stamps.final(stamp, lo, hi, claim, base, recent["stamp"] if recent and recent["counts"] else None)
    return {
        "team": team, "sql": sql, "x": x, "n": n, "rate": x / n if n else None, "lo": lo, "hi": hi,
        "target": stamps.target(claim, rules), "base": base, "base_x": base_x, "base_n": base_n, "leagues": leagues,
        "stamp": final, "core_stamp": stamp, "why": why, "recent": recent, "unit": reading.get("unit", "round"),
        "rounds": [{c: r[c] for c in (POOL_STRIP_COLUMNS if reading.get("unit") == "pool" else STRIP_COLUMNS)
                    if c in r.keys()} for r in rows],
        "ms": round((time.perf_counter() - t0) * 1000, 1),
    }
