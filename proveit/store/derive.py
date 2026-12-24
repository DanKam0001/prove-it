"""Turn raw rounds into the tables claims are checked against, and each map's minimap frame.

team_rounds: one row per team per round (each round appears twice, once from each side).
team_maps:   one row per team per map.
team_pool:   one row per team, league and qualifying map.
map_frames:  one schematic outline per map, drawn from the store's own positions (proveit/minimap.py).

Every cut-off (buy types, round positions, plant clock) comes from rules.md through proveit.rules. The rules file's
hash is stored in store_meta; the tables are rebuilt whenever rules.md changes.

    python -m proveit.store.derive
"""
from __future__ import annotations

import hashlib
import sqlite3
import sys
import time
from collections import Counter, defaultdict

from proveit import minimap
from proveit.agents import ROLE_NAMES, role_of
from proveit.config import DB_PATH, RULES_PATH
from proveit.rules import Rules, load_rules
from proveit.sites import nearest_site

TEAM_ROUNDS = """
CREATE TABLE team_rounds (
    series_id TEXT, game_id TEXT, event TEXT, league TEXT, played_on TEXT, map TEXT,
    round_num INTEGER, grid_round INTEGER, half INTEGER, round_type TEXT,
    team TEXT, team_id TEXT, opponent TEXT, opponent_id TEXT, side TEXT, won INTEGER,
    pistol_won INTEGER, post_pistol_won INTEGER, prev_won INTEGER, prev_buy TEXT,
    buy TEXT, opp_buy TEXT, loadout INTEGER, opp_loadout INTEGER,
    planted INTEGER, site TEXT, plant_s REAL, plant_time TEXT, win_type TEXT,
    first_kill INTEGER, first_death INTEGER, first_kill_weapon TEXT,
    weapons TEXT, agents TEXT, duelists INTEGER, initiators INTEGER, controllers INTEGER, sentinels INTEGER
)"""

TEAM_MAPS = """
CREATE TABLE team_maps (
    series_id TEXT, game_id TEXT, event TEXT, league TEXT, played_on TEXT, map TEXT,
    team TEXT, team_id TEXT, opponent TEXT, opponent_id TEXT,
    rounds_won INTEGER, rounds_lost INTEGER, won INTEGER,
    agents TEXT, duelists INTEGER, initiators INTEGER, controllers INTEGER, sentinels INTEGER
)"""

TEAM_POOL = """
CREATE TABLE team_pool (
    team TEXT, team_id TEXT, league TEXT, map TEXT,
    games INTEGER, maps_won INTEGER, maps_lost INTEGER, winning INTEGER,
    played_on TEXT, series_id TEXT, game_id TEXT
)"""


def rules_hash() -> str:
    return hashlib.sha256(RULES_PATH.read_bytes()).hexdigest()


def _bag(items) -> str:
    """',a,b,c,' so a query can test membership with instr(agents, ',viper,')."""
    return "," + ",".join(sorted(items)) + ","


def _roles(agents) -> list[int]:
    c = Counter(role_of(a) for a in agents)
    return [c[r] for r in ROLE_NAMES]


def plant_time(rules: Rules, s: float | None) -> str | None:
    if s is None:
        return None
    if s < rules.fast_plant_max_s:
        return "fast"
    if s >= rules.late_plant_min_s:
        return "late"
    return "mid"


def derive(con: sqlite3.Connection, rules: Rules | None = None) -> dict:
    rules = rules or load_rules()
    t0 = time.time()
    names = dict(con.execute("SELECT team_id, name FROM teams"))
    squad: dict[tuple, dict] = defaultdict(lambda: {"agents": [], "weapons": set()})
    for g, r, tid, agent, weapons in con.execute(
            "SELECT game_id, round_num, team_id, agent, weapons FROM round_players"):
        sq = squad[(g, r, tid)]
        if agent:
            sq["agents"].append(agent)
        sq["weapons"].update(w for w in (weapons or "").split(",") if w)
    rounds = con.execute("""
        SELECT r.series_id, r.game_id, s.event, s.league, substr(g.started_at, 1, 10), lower(g.map), r.round_num,
               r.atk_team_id, r.def_team_id, r.atk_loadout, r.def_loadout, r.winner_team_id, r.win_type,
               r.planted, r.plant_x, r.plant_y, r.plant_s, r.fk_team_id, r.fk_weapon
        FROM rounds r JOIN games g ON g.game_id = r.game_id JOIN series s ON s.series_id = r.series_id
        WHERE g.valid = 1
        ORDER BY r.game_id, r.round_num""").fetchall()
    by_game: dict[str, list] = defaultdict(list)
    for r in rounds:
        by_game[r[1]].append(r)
    played, bad_score, renumbered = [], [], []
    for gid, rs in by_game.items():
        wins = Counter(r[11] for r in rs)
        if not rules.map_can_end(*(sorted(wins.values(), reverse=True) + [0])[:2]):
            bad_score.append(gid)
            continue
        if [r[6] for r in rs] != list(range(1, len(rs) + 1)):
            renumbered.append(gid)
        # rules.md section 1: rounds numbered in play order; GRID's own number is kept as grid_round
        played += [(*r[:6], i, r[6], *r[7:]) for i, r in enumerate(rs, 1)]
    winners = {(r[1], r[6]): r[12] for r in played}
    loadouts = {(r[1], r[6]): {r[8]: r[10], r[9]: r[11]} for r in played}
    out, skipped = [], 0
    sites = {}
    for (sid, gid, event, league, day, mp, rn, grid_rn, atk, dfn, atk_lo, def_lo, winner, win_type, planted, px, py,
         ps, fk_team, fk_weapon) in played:
        if not atk or not dfn:
            skipped += 1
            continue
        pos = rules.round_in_half(rn)
        rtype = rules.round_type(rn)
        half = None if pos is None else (1 if rn <= rules.half_length else 2)
        start = None if pos is None else rn - pos + 1
        site = None
        if planted:
            site, _ = nearest_site(mp, px, py)
            sites[(gid, grid_rn)] = site
        for tid, opp, side, lo, opp_lo in ((atk, dfn, "attack", atk_lo, def_lo), (dfn, atk, "defense", def_lo, atk_lo)):
            pw = winners.get((gid, start)) if start else None
            ppw = winners.get((gid, start + 1)) if start else None
            # rules.md section 2: the previous round of the same half (none on a pistol or in overtime)
            prev_w = winners.get((gid, rn - 1)) if pos and pos > 1 else None
            prev_lo = loadouts.get((gid, rn - 1), {}).get(tid) if prev_w else None
            prev_buy = (None if prev_w is None else "pistol" if rules.round_type(rn - 1) == "pistol"
                        else rules.buy_type(prev_lo))
            sq = squad.get((gid, grid_rn, tid), {"agents": [], "weapons": set()})  # round_players keeps GRID's number
            out.append((
                sid, gid, event, league, day, mp, rn, grid_rn, half, rtype,
                names.get(tid, tid), tid, names.get(opp, opp), opp, side, int(winner == tid),
                None if pw is None else int(pw == tid), None if ppw is None else int(ppw == tid),
                None if prev_w is None else int(prev_w == tid), prev_buy,
                "pistol" if rtype == "pistol" else rules.buy_type(lo),
                "pistol" if rtype == "pistol" else rules.buy_type(opp_lo), lo, opp_lo,
                int(bool(planted)), site, ps if planted else None, plant_time(rules, ps) if planted else None,
                win_type, int(fk_team == tid), int(fk_team == opp), fk_weapon,
                _bag(sq["weapons"]), _bag(sq["agents"]), *_roles(sq["agents"]),
            ))
    con.execute("DROP TABLE IF EXISTS team_rounds")
    con.execute("DROP TABLE IF EXISTS team_maps")
    con.execute("DROP TABLE IF EXISTS team_pool")
    con.execute(TEAM_ROUNDS)
    con.execute(TEAM_MAPS)
    con.execute(TEAM_POOL)
    con.executemany(f"INSERT INTO team_rounds VALUES ({','.join('?' * 38)})", out)
    con.executemany("UPDATE rounds SET plant_site=? WHERE game_id=? AND round_num=?",
                    [(s, g, r) for (g, r), s in sites.items()])

    maps = []
    per_map: dict[tuple, dict] = {}
    for row in out:
        key = (row[1], row[11])
        m = per_map.setdefault(key, {"row": row, "won": 0, "lost": 0, "comps": Counter()})
        m["won" if row[15] else "lost"] += 1
        m["comps"][row[33]] += 1  # agents
    for (gid, tid), m in per_map.items():
        r = m["row"]
        if m["won"] == m["lost"]:
            continue
        comp = m["comps"].most_common(1)[0][0]
        agents = [a for a in comp.split(",") if a]
        maps.append((r[0], gid, r[2], r[3], r[4], r[5], r[10], tid, r[12], r[13], m["won"], m["lost"],
                     int(m["won"] > m["lost"]), comp, *_roles(agents)))
    con.executemany(f"INSERT INTO team_maps VALUES ({','.join('?' * 18)})", maps)
    con.execute("""
        INSERT INTO team_pool
        SELECT team, team_id, league, map, games, maps_won, games - maps_won,
               CAST(maps_won > games - maps_won AS INTEGER), played_on, series_id, game_id
        FROM (
            SELECT tm.team, tm.team_id, tm.league, tm.map, tm.played_on, tm.series_id, tm.game_id,
                   count(*) OVER pool AS games, sum(tm.won) OVER pool AS maps_won,
                   row_number() OVER (
                       PARTITION BY tm.team, tm.league, tm.map
                       ORDER BY coalesce(g.started_at, tm.played_on) DESC, tm.series_id DESC, tm.game_id DESC
                   ) AS latest
            FROM team_maps tm LEFT JOIN games g ON g.game_id = tm.game_id
            WINDOW pool AS (PARTITION BY tm.team, tm.league, tm.map)
        )
        WHERE latest = 1 AND games >= ?""", (rules.pool["min_games"],))
    pools = con.execute("SELECT count(*) FROM team_pool").fetchone()[0]
    for ix in ("team", "league", "map", "opponent"):
        con.execute(f"CREATE INDEX ix_tr_{ix} ON team_rounds ({ix})")
        con.execute(f"CREATE INDEX ix_tm_{ix} ON team_maps ({ix})")
    for ix in ("team", "league", "map"):
        con.execute(f"CREATE INDEX ix_tp_{ix} ON team_pool ({ix})")
    frames = minimap.build_all(con)
    con.execute("CREATE TABLE IF NOT EXISTS store_meta (key TEXT PRIMARY KEY, value TEXT)")
    con.executemany("INSERT OR REPLACE INTO store_meta VALUES (?,?)", [
        ("rules_sha256", rules_hash()), ("derived_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
        ("team_rounds", str(len(out))), ("team_maps", str(len(maps))), ("team_pool", str(pools)),
        ("rounds_without_sides", str(skipped)),
        ("maps_score_impossible", ",".join(sorted(bad_score))), ("maps_renumbered", ",".join(sorted(renumbered)))])
    con.commit()
    return {"team_rounds": len(out), "team_maps": len(maps), "team_pool": pools, "map_frames": frames,
            "rounds_without_sides": skipped,
            "maps_score_impossible": len(bad_score), "maps_renumbered": len(renumbered),
            "seconds": round(time.time() - t0, 1)}


def is_current(con: sqlite3.Connection) -> bool:
    try:
        row = con.execute("SELECT value FROM store_meta WHERE key='rules_sha256'").fetchone()
    except sqlite3.OperationalError:
        return False
    return bool(row) and row[0] == rules_hash()


def main() -> int:
    con = sqlite3.connect(DB_PATH)
    print(derive(con))
    return 0


if __name__ == "__main__":
    sys.exit(main())
