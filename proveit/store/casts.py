"""Load the ability casts from the supplements (val-ability-supplements/<series>.jsonl.zst) into the round store.

Run after ingest: a cast is placed using the store's own rounds and players, never the feed again.

- Round: the round of that game whose buy phase began last at or before the cast. A cast after that round was won
  (the end-of-round phase) or before the map's first round belongs to no round and is left out.
- t_s: seconds after the barriers dropped, so a cast in the buy phase has a negative time.
- Team and agent: the caster's row in round_players for that round. Side: the team's side in that round.
- Position: the supplement's interpolated position; when its frames are too far apart (`gap_exceeded`), the nearer
  frame. It is where the caster stood, not where the ability landed. site = the bomb site nearest that spot.

Resumable (series in cast_log are skipped). One process; it only reads the small supplement files.

    python -m proveit.store.casts
"""
from __future__ import annotations

import argparse
import bisect
import json
import sqlite3
import sys
import time
from collections import Counter

import orjson

from proveit.config import DATA_DIR
from proveit.sites import nearest_site
from proveit.store.ingest import _lines, connect, ts

SUPPLEMENTS = DATA_DIR / "val-ability-supplements"
COLUMNS = ("series_id", "game_id", "round_num", "t_s", "player_id", "team_id", "side", "agent", "ability", "slot",
           "x", "y", "site", "in_grid")


def position(c: dict) -> tuple[float | None, float | None]:
    if c.get("quality") == "gap_exceeded":
        frames = [f for f in (c.get("frame_before"), c.get("frame_after")) if f]
        p = (min(frames, key=lambda f: abs(f["offset_ms"])) if frames else {}).get("position") or {}
    else:
        p = (c.get("interpolated") or {}).get("position") or {}
    return p.get("x"), p.get("y")


def place(sid: str, casts, rounds: dict, players: dict, maps: dict) -> tuple[list[tuple], Counter]:
    """casts: supplement rows. rounds: game -> [(started, barrier_drop, ended, round_num, atk, def)] by start.
    players: (game, round_num, player_id) -> (team_id, agent). Returns rows for the casts table and what was dropped."""
    out, why = [], Counter()
    starts = {g: [r[0] for r in rs] for g, rs in rounds.items()}
    for c in casts:
        g = c["game_id"]
        if g not in rounds:
            why["game not in the store"] += 1
            continue
        t = ts(c["occurred_at"])
        i = bisect.bisect_right(starts[g], t) - 1
        if i < 0:
            why["before the map's first round"] += 1
            continue
        _, fe, end, rn, atk, dfn = rounds[g][i]
        if end is not None and t > end:
            why["after the round was won"] += 1
            continue
        p = players.get((g, rn, c["player_id"]))
        if fe is None or p is None:
            why["caster or barrier time missing"] += 1
            continue
        team, agent = p
        x, y = position(c)
        out.append((sid, g, rn, round(t - fe, 3), c["player_id"], team,
                    "attack" if team == atk else "defense" if team == dfn else None, agent, c["ability"], c["slot"],
                    x, y, nearest_site(maps.get(g), x, y)[0], int(bool(c["in_grid"]))))
        why["kept"] += 1
    return out, why


def _store_rows(con: sqlite3.Connection, sid: str) -> tuple[dict, dict, dict]:
    rounds: dict[str, list] = {}
    for g, rn, st, fe, end, atk, dfn in con.execute(
            "SELECT game_id, round_num, started_at, freeze_end_at, ended_at, atk_team_id, def_team_id FROM rounds "
            "WHERE series_id = ? AND started_at IS NOT NULL", (sid,)):
        rounds.setdefault(g, []).append((ts(st), ts(fe) if fe else None, ts(end) if end else None, rn, atk, dfn))
    for rs in rounds.values():
        rs.sort()
    marks = ",".join("?" * len(rounds))
    players = {(g, rn, pid): (tid, agent) for g, rn, pid, tid, agent in con.execute(
        f"SELECT game_id, round_num, player_id, team_id, agent FROM round_players WHERE game_id IN ({marks})",
        list(rounds))}
    maps = dict(con.execute(f"SELECT game_id, lower(map) FROM games WHERE game_id IN ({marks})", list(rounds)))
    return rounds, players, maps


def load_series(con: sqlite3.Connection, sid: str) -> Counter:
    rounds, players, maps = _store_rows(con, sid)
    path = SUPPLEMENTS / f"{sid}.jsonl.zst"
    if not path.exists():
        why = Counter({"no supplement file": 1})
        rows = []
    elif not rounds:
        why = Counter({"no round times in the store (run ingest --redo)": 1})
        rows = []
    else:
        rows, why = place(sid, (orjson.loads(ln) for ln in _lines(path)), rounds, players, maps)
    con.execute("DELETE FROM casts WHERE series_id = ?", (sid,))
    con.executemany(f"INSERT INTO casts ({','.join(COLUMNS)}) VALUES ({','.join('?' * len(COLUMNS))})", rows)
    con.execute("INSERT OR REPLACE INTO cast_log VALUES (?,?,?)", (sid, len(rows), json.dumps(why, sort_keys=True)))
    con.commit()
    return why


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--series", nargs="*", help="load these series ids again")
    ap.add_argument("--redo", action="store_true", help="forget the cast log and start over")
    args = ap.parse_args(argv)
    con = connect()
    if {r[1] for r in con.execute("PRAGMA table_info(casts)")} != set(COLUMNS) or args.redo:
        con.executescript("DROP TABLE IF EXISTS casts; DELETE FROM cast_log;")
        con.close()
        con = connect()  # recreates casts from schema.sql
    if args.series:
        todo = list(args.series)
    else:
        done = {r[0] for r in con.execute("SELECT series_id FROM cast_log")}
        todo = [r[0] for r in con.execute("SELECT series_id FROM ingest_log WHERE status = 'ok' ORDER BY series_id")
                if r[0] not in done]
    print(f"loading casts for {len(todo)} series", flush=True)
    t0, total = time.time(), Counter()
    for k, sid in enumerate(todo, 1):
        total += load_series(con, sid)
        if k % 100 == 0:
            print(f"  {k} series, {total['kept']} casts kept", flush=True)
    print(f"done in {time.time() - t0:.0f}s: {dict(total)}", flush=True)
    n = con.execute("SELECT COUNT(*), COUNT(DISTINCT series_id) FROM casts").fetchone()
    print(f"store now holds {n[0]} casts from {n[1]} series", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
