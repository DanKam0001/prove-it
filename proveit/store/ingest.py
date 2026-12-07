"""Build the local round store from the GRID VALORANT feeds.

Resumable (series already in ingest_log are skipped), cheap (a line is only parsed when it holds an event
type we need) and chunked (--limit). At most 2 worker processes.

    python -m proveit.store.ingest --limit 50
    python -m proveit.store.ingest --series 2972913
"""
from __future__ import annotations

import argparse
import csv
import io
import sqlite3
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import orjson
import zstandard

from proveit.config import DATA_DIR, DB_PATH

NEEDED = (b"grid-started-feed", b"started-game", b"game-started-round", b"round-ended-freezetime",
          b"team-won-round", b"plantBomb", b"defuseBomb", b"explodeBomb", b"player-killed-player", b"-!")
PLANT_KEYS = ("planted", "plant_x", "plant_y", "plant_at", "planter_id", "plant_team")
NON_WEAPONS = {"melee", "lightshield", "heavyshield", "regenshield", "spike", "bomb"}
SIDE = {"attacker": "attack", "defender": "defense"}


def league_of(event: str) -> str:
    if event.startswith("VCT Americas"):
        return "VCT Americas 2025"
    if event.startswith("VALORANT Masters"):
        return "Masters 2025"
    if event.startswith("Game Changers Championship"):
        return "GC Championship"
    if event.startswith("Game Changers "):
        return "GC " + event.split(" - ")[0].replace("Game Changers ", "").strip()
    return event


def ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def _lines(path: Path):
    with open(path, "rb") as fh:
        reader = zstandard.ZstdDecompressor().stream_reader(fh, read_size=1 << 20)
        yield from io.BufferedReader(reader, buffer_size=1 << 20)


def _game_in(state: dict, gid: str | None) -> dict | None:
    games = state.get("games") or []
    for g in games:
        if g.get("id") == gid:
            return g
    for g in reversed(games):
        if g.get("started") and not g.get("finished"):
            return g
    return games[-1] if games else None


def _delta_game_id(e: dict) -> str | None:
    games = (e.get("seriesStateDelta") or {}).get("games") or []
    return games[0].get("id") if games else None


def parse_series(sid: str) -> dict:
    """Stream one series file and return rows for the round store."""
    t0 = time.time()
    path = DATA_DIR / "val" / f"events_{sid}_grid.jsonl.zst"
    rounds: dict[tuple, dict] = {}
    kills: dict[tuple, list] = {}
    players: dict[tuple, list] = {}
    games: dict[str, dict] = {}
    rolled, merged = set(), set()
    cur_game, cur_round = None, None
    reversed_rounds = 0
    notes = []

    def rnd(g, r):
        return rounds.setdefault((g, r), {"game_id": g, "round_num": r})

    for line in _lines(path):
        if not any(n in line for n in NEEDED):
            continue
        env = orjson.loads(line)
        at = env["occurredAt"]
        for e in env["events"]:
            t = e["type"]
            if t == "series-!started-game":
                for side in ("target", "actor"):
                    if (e.get(side) or {}).get("type") == "game":
                        rolled.add(e[side]["id"])
            elif t == "game-!started-round":
                # GRID reverses a round it is about to replay: forget everything recorded for it
                g = e["actor"]["id"]
                sd = e["target"].get("stateDelta") or e["target"].get("state") or {}
                r = sd.get("sequenceNumber")
                if r is None:
                    continue
                rounds.pop((g, r), None)
                kills.pop((g, r), None)
                players.pop((g, r), None)
                reversed_rounds += 1
                cur_game, cur_round = g, r - 1
            elif t == "team-!won-round":
                tgt = e["target"].get("state") or e["target"].get("stateDelta") or {}
                r = tgt.get("sequenceNumber", cur_round)
                g = _delta_game_id(e) or cur_game
                if (g, r) in rounds:
                    for k in ("winner_team_id", "win_type", "ended_at"):
                        rounds[(g, r)].pop(k, None)
            elif t == "player-!completed-plantBomb" and cur_game is not None:
                for k in PLANT_KEYS:
                    rounds.get((cur_game, cur_round), {}).pop(k, None)
            elif t in ("player-!completed-defuseBomb", "player-!completed-explodeBomb") and cur_game is not None:
                rounds.get((cur_game, cur_round), {}).pop("defused" if "defuse" in t else "exploded", None)
            elif t == "player-!killed-player" and cur_game is not None:
                kid = ((e["actor"].get("state") or {}).get("id")) or e["actor"].get("id")
                vid = ((e["target"].get("state") or {}).get("id")) or e["target"].get("id")
                ks = kills.get((cur_game, cur_round)) or []
                for i in range(len(ks) - 1, -1, -1):
                    if ks[i]["killer_id"] == kid and ks[i]["victim_id"] == vid:
                        del ks[i]
                        break
            elif t == "game-started-round":
                g = e["actor"]["id"]
                sd = e["target"].get("stateDelta") or e["target"].get("state") or {}
                r = sd.get("sequenceNumber")
                if r is None:
                    continue
                if (g, r) in rounds and rounds[(g, r)].get("winner_team_id"):
                    merged.add(g)  # round numbers restarted inside one GRID game with no reversal: two maps merged
                elif (g, r) in rounds:
                    kills.pop((g, r), None)  # round restarted before it finished: keep the replay only
                    for k in PLANT_KEYS:
                        rounds[(g, r)].pop(k, None)
                cur_game, cur_round = g, r
                rnd(g, r)["started_at"] = at
            elif t == "round-ended-freezetime" and cur_game is not None:
                row = rnd(cur_game, cur_round)
                row["freeze_end_at"] = at
                if not e.get("includesFullState"):
                    continue
                gs = _game_in(e.get("seriesState") or {}, cur_game)
                if not gs or gs.get("id") != cur_game:
                    continue
                m = gs.get("map") or {}
                b = m.get("bounds") or {}
                games[cur_game] = {"map": m.get("name"), "min_x": (b.get("min") or {}).get("x"),
                                   "min_y": (b.get("min") or {}).get("y"), "max_x": (b.get("max") or {}).get("x"),
                                   "max_y": (b.get("max") or {}).get("y")}
                plist = []
                for tm in gs.get("teams") or []:
                    side = SIDE.get(tm.get("side"))
                    if side == "attack":
                        row.update(atk_team_id=tm["id"], atk_loadout=tm.get("loadoutValue"), atk_money=tm.get("money"))
                    elif side == "defense":
                        row.update(def_team_id=tm["id"], def_loadout=tm.get("loadoutValue"), def_money=tm.get("money"))
                    for p in tm.get("players") or []:
                        items = ((p.get("inventory") or {}).get("items")) or []
                        weapons = ",".join(sorted({it["id"] for it in items if it.get("id") and it["id"] not in NON_WEAPONS}))
                        plist.append((cur_game, cur_round, tm["id"], p.get("id"), p.get("name"),
                                      (p.get("character") or {}).get("id"), p.get("loadoutValue"), p.get("money"), weapons))
                players[(cur_game, cur_round)] = plist
            elif t == "player-completed-plantBomb" and cur_game is not None:
                st = e["actor"].get("state") or {}
                pos = (st.get("game") or {}).get("position") or {}
                rnd(cur_game, cur_round).update(planted=1, plant_x=pos.get("x"), plant_y=pos.get("y"), plant_at=at,
                                                planter_id=st.get("id"), plant_team=st.get("teamId"))
            elif t == "player-completed-defuseBomb" and cur_game is not None:
                rnd(cur_game, cur_round)["defused"] = 1
            elif t == "player-completed-explodeBomb" and cur_game is not None:
                rnd(cur_game, cur_round)["exploded"] = 1
            elif t == "player-killed-player" and cur_game is not None:
                a, v = e["actor"], e["target"]
                ast, vst = a.get("state") or {}, v.get("state") or {}
                rd = (a.get("stateDelta") or {}).get("round") or {}
                wk = rd.get("weaponKills") or ((a.get("stateDelta") or {}).get("game") or {}).get("weaponKills") or {}
                weapon = next(iter(wk), None)
                kp = (ast.get("game") or {}).get("position") or {}
                vp = (vst.get("game") or {}).get("position") or {}
                kills.setdefault((cur_game, cur_round), []).append(
                    {"at": at, "killer_id": ast.get("id"), "killer_team": ast.get("teamId"),
                     "killer_side": SIDE.get(ast.get("side")), "victim_id": vst.get("id"),
                     "victim_team": vst.get("teamId"), "weapon": weapon, "flag_first": bool(rd.get("firstKill")),
                     "kx": kp.get("x"), "ky": kp.get("y"), "vx": vp.get("x"), "vy": vp.get("y")})
            elif t == "team-won-round":
                tgt = e["target"].get("state") or e["target"].get("stateDelta") or {}
                r = tgt.get("sequenceNumber", cur_round)
                g = _delta_game_id(e) or cur_game
                if g is None or r is None:
                    continue
                rd = (e["actor"].get("stateDelta") or {}).get("round") or {}
                rnd(g, r).update(winner_team_id=e["actor"]["id"], win_type=rd.get("winType") or None, ended_at=at)

    out_rounds, out_kills, out_players = [], [], []
    bad = rolled | merged
    if merged:
        notes.append(f"merged games skipped: {sorted(merged)}")
    if rolled:
        notes.append(f"rolled back: {len(rolled)}")
    if reversed_rounds:
        notes.append(f"rounds replayed: {reversed_rounds}")
    for (g, r), row in sorted(rounds.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        if g in bad or not row.get("winner_team_id"):
            continue
        fe = ts(row["freeze_end_at"]) if row.get("freeze_end_at") else None
        ks = kills.get((g, r), [])
        first = ks[0] if ks else None
        plant_s = ts(row["plant_at"]) - fe if (fe and row.get("plant_at")) else None
        out_rounds.append({
            "series_id": sid, "game_id": g, "round_num": r, "freeze_end_at": row.get("freeze_end_at"),
            "atk_team_id": row.get("atk_team_id"), "def_team_id": row.get("def_team_id"),
            "atk_loadout": row.get("atk_loadout"), "def_loadout": row.get("def_loadout"),
            "atk_money": row.get("atk_money"), "def_money": row.get("def_money"),
            "winner_team_id": row["winner_team_id"], "win_type": row.get("win_type"),
            "planted": row.get("planted", 0), "plant_x": row.get("plant_x"), "plant_y": row.get("plant_y"),
            "plant_s": plant_s, "planter_id": row.get("planter_id"), "plant_site": None,
            "defused": row.get("defused", 0), "exploded": row.get("exploded", 0),
            "fk_team_id": first["killer_team"] if first else None,
            "fk_killer_id": first["killer_id"] if first else None,
            "fk_victim_id": first["victim_id"] if first else None,
            "fk_weapon": first["weapon"] if first else None,
            "fk_s": (ts(first["at"]) - fe) if (first and fe) else None,
            "fk_x": first["kx"] if first else None, "fk_y": first["ky"] if first else None,
            "fv_x": first["vx"] if first else None, "fv_y": first["vy"] if first else None,
            "started_at": row.get("started_at"), "ended_at": row.get("ended_at"),
        })
        for i, k in enumerate(ks):
            out_kills.append((sid, g, r, i, (ts(k["at"]) - fe) if fe else None, k["killer_id"], k["killer_team"],
                              k["killer_side"], k["victim_id"], k["victim_team"], k["weapon"], int(i == 0),
                              k["kx"], k["ky"], k["vx"], k["vy"]))
        out_players.extend(players.get((g, r), []))
    return {"series_id": sid, "rounds": out_rounds, "kills": out_kills, "players": out_players,
            "games": {g: v for g, v in games.items() if g not in bad}, "seconds": time.time() - t0,
            "note": "; ".join(notes)}


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript((Path(__file__).with_name("schema.sql")).read_text(encoding="utf-8"))
    have = {r[1] for r in con.execute("PRAGMA table_info(rounds)")}
    for col in ("started_at", "ended_at"):  # stores built before the round times were kept
        if col not in have:
            con.execute(f"ALTER TABLE rounds ADD COLUMN {col} TEXT")
    return con


def load_meta(con: sqlite3.Connection) -> None:
    with open(DATA_DIR / "val" / "series.csv", newline="", encoding="utf-8") as f:
        rows = [(r["series_id"], r["event"], r["stage"], league_of(r["event"]), r["scheduled_start"])
                for r in csv.DictReader(f)]
    con.executemany("INSERT OR REPLACE INTO series VALUES (?,?,?,?,?)", rows)
    with open(DATA_DIR / "meta" / "teams.csv", newline="", encoding="utf-8") as f:
        rows = [(r["team_id"], r["name"], r["other_names"]) for r in csv.DictReader(f) if r["title"] == "val"]
    con.executemany("INSERT OR REPLACE INTO teams VALUES (?,?,?)", rows)
    with open(DATA_DIR / "meta" / "games.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["title"] != "val":
                continue
            con.execute("INSERT OR IGNORE INTO games (game_id, series_id, game_number, map, started_at, session, valid)"
                        " VALUES (?,?,?,?,?,?,?)", (r["game_id"], r["series_id"], int(r["game_number"]), r["map"],
                                                     r["started_at"], int(r["session"] or 1),
                                                     int(r["session_valid"] == "True")))
    con.commit()


def write_result(con: sqlite3.Connection, res: dict) -> None:
    sid = res["series_id"]
    con.execute("DELETE FROM rounds WHERE series_id=?", (sid,))
    con.execute("DELETE FROM kills WHERE series_id=?", (sid,))
    gids = list(res["games"])
    for g in {r["game_id"] for r in res["rounds"]}:
        con.execute("DELETE FROM round_players WHERE game_id=?", (g,))
    if res["rounds"]:
        cols = list(res["rounds"][0])
        con.executemany(f"INSERT OR REPLACE INTO rounds ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                        [tuple(r[c] for c in cols) for r in res["rounds"]])
    con.executemany("INSERT INTO kills VALUES (" + ",".join("?" * 16) + ")", res["kills"])
    con.executemany("INSERT INTO round_players VALUES (?,?,?,?,?,?,?,?,?)", res["players"])
    for g in gids:
        v = res["games"][g]
        con.execute("UPDATE games SET min_x=?, min_y=?, max_x=?, max_y=? WHERE game_id=?",
                    (v["min_x"], v["min_y"], v["max_x"], v["max_y"], g))
        if v["map"]:
            con.execute("UPDATE games SET map=? WHERE game_id=?", (v["map"], g))  # the feed's games[].map.name wins
    con.execute("INSERT OR REPLACE INTO ingest_log VALUES (?,?,?,?,?)",
                (sid, "ok", len(res["rounds"]), round(res["seconds"], 2), res["note"]))
    con.commit()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=20, help="series to ingest in this run")
    ap.add_argument("--series", nargs="*", help="ingest these series ids (re-ingests them)")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--redo", action="store_true", help="forget the ingest log and start over")
    args = ap.parse_args(argv)
    workers = max(1, min(2, args.workers))
    con = connect()
    load_meta(con)
    if args.redo:
        con.execute("DELETE FROM ingest_log")
        con.commit()
    if args.series:
        todo = list(args.series)
    else:
        done = {r[0] for r in con.execute("SELECT series_id FROM ingest_log WHERE status='ok'")}
        valid_series = {r[0] for r in con.execute("SELECT DISTINCT series_id FROM games")}
        allsids = [r[0] for r in con.execute("SELECT series_id FROM series ORDER BY scheduled_start")]
        todo = [s for s in allsids if s not in done and s in valid_series][: args.limit]
    print(f"ingesting {len(todo)} series with {workers} worker(s)", flush=True)
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(parse_series, todo):
            write_result(con, res)
            print(f"  {res['series_id']}: {len(res['rounds'])} rounds in {res['seconds']:.1f}s {res['note']}", flush=True)
    total = con.execute("SELECT COUNT(*), COUNT(DISTINCT series_id) FROM rounds").fetchone()
    print(f"done in {time.time() - t0:.0f}s; store now holds {total[0]} rounds from {total[1]} series", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
