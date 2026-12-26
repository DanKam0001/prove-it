"""Hand labels for eval/hunches.jsonl by plain counting.

This script does not use the round store, the query engine or the claim parser. It reads the raw GRID files itself,
counts the rounds each hand reading in eval/hunches.jsonl asks about, and applies rules.md (which it parses itself)
to give each reading its stamp. The scorer compares the product's stamps against these.

    python eval/label_by_count.py            # extract rows once (cached in local_data/), then label
    python eval/label_by_count.py --rebuild  # re-read every raw file first

Writes eval/labels.json: counts and stamps only, no rows.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import pickle
import re
import sys
import time
import tomllib
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import orjson
import zstandard

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from proveit.agents import ROLES  # noqa: E402  (tables only: agent -> role)
from proveit.config import DATA_DIR, LOCAL_DIR  # noqa: E402
from proveit.sites import SITE_CENTRES  # noqa: E402  (table only: site centres)

ROWS_CACHE = LOCAL_DIR / "label_rows.pkl"
HUNCHES = ROOT / "eval" / "hunches.jsonl"
OUT = ROOT / "eval" / "labels.json"
KEEP = (b"started-game", b"started-round", b"round-ended-freezetime", b"won-round", b"plantBomb",
        b"killed-player")


def load_rules() -> tuple[dict, str]:
    text = (ROOT / "rules.md").read_text(encoding="utf-8")
    block = re.search(r"```toml\s*\n(.*?)```", text, re.S).group(1)
    return tomllib.loads(block), hashlib.sha256(text.encode()).hexdigest()


def league(event: str) -> str:
    if event.startswith("VCT Americas"):
        return "VCT Americas 2025"
    if event.startswith("VALORANT Masters"):
        return "Masters 2025"
    if event.startswith("Game Changers Championship"):
        return "GC Championship"
    return "GC " + event.split(" - ")[0].replace("Game Changers ", "").strip()


# ---------------------------------------------------------------- reading one raw file

def seq(e: dict) -> int | None:
    t = e.get("target") or {}
    return (t.get("state") or t.get("stateDelta") or {}).get("sequenceNumber")


def read_series(sid: str) -> list[dict]:
    """Every finished round of the file as {game, round, at, teams{id: side, loadout, agents, weapons}, ...}."""
    path = DATA_DIR / "val" / f"events_{sid}_grid.jsonl.zst"
    if not path.exists():
        return []
    rounds: dict[tuple, dict] = {}
    rolled, broken = set(), set()
    cur = (None, None)
    with open(path, "rb") as fh:
        for line in io.BufferedReader(zstandard.ZstdDecompressor().stream_reader(fh)):
            if not any(k in line for k in KEEP):
                continue
            env = orjson.loads(line)
            for e in env["events"]:
                t = e["type"]
                if t == "series-!started-game":
                    for k in ("actor", "target"):
                        if (e.get(k) or {}).get("type") == "game":
                            rolled.add(e[k]["id"])
                elif t == "game-started-round":
                    key = (e["actor"]["id"], seq(e))
                    if key in rounds and "winner" in rounds[key]:
                        broken.add(key[0])
                    rounds[key] = {"kills": []}
                    cur = key
                elif t == "game-!started-round":
                    key = (e["actor"]["id"], seq(e))
                    rounds.pop(key, None)
                    cur = (key[0], key[1] - 1 if key[1] else None)
                elif t in ("team-won-round", "team-!won-round"):
                    games = (e.get("seriesStateDelta") or {}).get("games") or []
                    key = (games[0]["id"] if games else cur[0], seq(e) or cur[1])
                    if key in rounds:
                        if t == "team-won-round":
                            rounds[key]["winner"] = e["actor"]["id"]
                        else:
                            rounds[key].pop("winner", None)
                elif cur not in rounds:
                    continue
                elif t == "round-ended-freezetime" and e.get("includesFullState"):
                    r = rounds[cur]
                    r["at"] = env["occurredAt"]
                    for g in (e.get("seriesState") or {}).get("games") or []:
                        if g.get("id") != cur[0]:
                            continue
                        r["map"] = (g.get("map") or {}).get("name")
                        r["teams"] = {}
                        for tm in g.get("teams") or []:
                            ps = tm.get("players") or []
                            r["teams"][tm["id"]] = {
                                "side": tm.get("side"), "loadout": tm.get("loadoutValue"),
                                "agents": sorted((p.get("character") or {}).get("id") or "" for p in ps),
                                "weapons": {it.get("id") for p in ps for it in (p.get("inventory") or {}).get("items")
                                            or []},
                            }
                elif t == "player-completed-plantBomb":
                    st = e["actor"].get("state") or {}
                    pos = (st.get("game") or {}).get("position") or {}
                    rounds[cur]["plant"] = (pos.get("x"), pos.get("y"), env["occurredAt"], st.get("teamId"))
                elif t == "player-!completed-plantBomb":
                    rounds[cur].pop("plant", None)
                elif t == "player-killed-player":
                    a = e["actor"]
                    wk = ((a.get("stateDelta") or {}).get("round") or {}).get("weaponKills") or {}
                    rounds[cur]["kills"].append(((a.get("state") or {}).get("id"), (e["target"].get("state") or {})
                                                 .get("id"), (a.get("state") or {}).get("teamId"), next(iter(wk), None)))
                elif t == "player-!killed-player":
                    killer = (e["actor"].get("state") or {}).get("id")
                    victim = (e["target"].get("state") or {}).get("id")
                    ks = rounds[cur]["kills"]
                    for i in range(len(ks) - 1, -1, -1):
                        if ks[i][0] == killer and ks[i][1] == victim:
                            del ks[i]
                            break
    out = []
    for (g, r), v in rounds.items():
        if g in rolled or g in broken or "winner" not in v or len(v.get("teams") or {}) != 2:
            continue
        out.append({"series": sid, "game": g, "round": r, **v})
    return out


def map_can_end(wins: Counter, half: int) -> bool:
    """rules.md section 1: first to half + 1 with a two-round lead, or a two-round overtime margin."""
    sc = sorted(wins.values(), reverse=True) + [0]
    hi, lo, need = sc[0], sc[1], half + 1
    return (hi == need and lo <= need - 2) or (lo >= need - 1 and hi == lo + 2)


def team_rows(raw: list[dict], meta: dict, rules: dict) -> tuple[list[dict], list[dict]]:
    """One row per team per round, one row per team per map."""
    half = rules["rounds"]["half_length"]
    rows, maps = [], []
    by_game: dict[str, list[dict]] = {}
    for r in raw:
        if r["game"] in meta["valid_games"]:
            by_game.setdefault(r["game"], []).append(r)
    for g, rs in by_game.items():
        gm = meta["valid_games"][g]
        wins = Counter(r["winner"] for r in rs)
        if not map_can_end(wins, half):
            continue
        # rounds numbered in play order: a round number GRID skipped is closed up
        rs = [{**r, "round": i} for i, r in enumerate(sorted(rs, key=lambda r: r["round"]), 1)]
        winner = {r["round"]: r["winner"] for r in rs}
        comps: dict[str, Counter] = {}
        for r in rs:
            plant = r.get("plant")
            site = None
            if plant and plant[0] is not None:
                centres = SITE_CENTRES.get(gm["map"], {})
                site = min(centres, key=lambda s: math.dist(centres[s], plant[:2])) if centres else None
            plant_s = None
            if plant and r.get("at"):
                plant_s = (datetime.fromisoformat(plant[2].replace("Z", "+00:00"))
                           - datetime.fromisoformat(r["at"].replace("Z", "+00:00"))).total_seconds()
            fk = r["kills"][0] if r["kills"] else None
            pos = None if r["round"] > 2 * half else (r["round"] - 1) % half + 1
            start = r["round"] - pos + 1 if pos else None
            for tid, tm in r["teams"].items():
                opp = next(o for o in r["teams"] if o != tid)
                comps.setdefault(tid, Counter())[tuple(tm["agents"])] += 1
                rows.append({
                    "game": g, "map": gm["map"], "league": gm["league"], "date": gm["date"], "round": r["round"],
                    "team": tid, "opp": opp, "side": {"attacker": "attack", "defender": "defense"}.get(tm["side"]),
                    "won": r["winner"] == tid, "pos": pos, "half": (1 if r["round"] <= half else 2) if pos else None,
                    "pistol_won": winner[start] == tid if pos and start in winner else None,
                    "post_pistol_won": winner[start + 1] == tid if pos and start + 1 in winner else None,
                    "loadout": tm["loadout"], "opp_loadout": r["teams"][opp]["loadout"],
                    "planted": plant is not None, "site": site, "plant_s": plant_s,
                    "fk": bool(fk) and fk[2] == tid, "fd": bool(fk) and fk[2] == opp, "fk_weapon": fk[3] if fk else None,
                    "weapons": tm["weapons"],
                })
        teams = list(comps)
        for tid in teams:
            opp = next((o for o in teams if o != tid), None)
            if opp is None or wins[tid] == wins[opp]:
                continue
            maps.append({"game": g, "map": gm["map"], "league": gm["league"], "date": gm["date"], "team": tid,
                         "opp": opp, "won": wins[tid] > wins[opp], "agents": comps[tid].most_common(1)[0][0]})
    return rows, maps


def load_meta() -> dict:
    with open(DATA_DIR / "val" / "series.csv", newline="", encoding="utf-8") as f:
        series = {r["series_id"]: r for r in csv.DictReader(f)}
    valid = {}
    with open(DATA_DIR / "meta" / "games.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["title"] == "val" and r["session_valid"] == "True" and r["series_id"] in series:
                valid[r["game_id"]] = {"map": (r["map"] or "").lower(), "date": r["started_at"][:10],
                                       "league": league(series[r["series_id"]]["event"])}
    names: dict[str, set] = {}
    with open(DATA_DIR / "meta" / "teams.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["title"] == "val":
                names.setdefault(r["name"], set()).add(r["team_id"])
    return {"series": sorted(series), "valid_games": valid, "team_ids": names}


def _work(args):
    sid, meta, rules = args
    return team_rows(read_series(sid), meta, rules)


def extract(meta: dict, rules: dict) -> dict:
    t0 = time.time()
    rows, maps = [], []
    with ProcessPoolExecutor(max_workers=2) as ex:
        for i, (r, m) in enumerate(ex.map(_work, [(s, meta, rules) for s in meta["series"]]), 1):
            rows += r
            maps += m
            if i % 50 == 0:
                print(f"  {i}/{len(meta['series'])} files, {len(rows)} team-rounds, {time.time() - t0:.0f}s", flush=True)
    data = {"rows": rows, "maps": maps, "seconds": time.time() - t0}
    LOCAL_DIR.mkdir(exist_ok=True)
    ROWS_CACHE.write_bytes(pickle.dumps(data))
    return data


# ---------------------------------------------------------------- counting one hand reading

def buy_type(v, rules) -> str | None:
    if v is None:
        return None
    b = rules["buy"]
    return "eco" if v < b["eco_max"] else "semi-eco" if v < b["semi_eco_max"] else \
        "semi-buy" if v < b["full_min"] else "full"


def pool_rows(maps: list[dict], meta: dict, rules: dict) -> list[dict]:
    """Count each team's league-map record without relying on the derived pool table."""
    names = {}
    for name, ids in meta["team_ids"].items():
        for tid in ids:
            names.setdefault(tid, set()).add(name)
    groups = {}
    for row in maps:
        for team in names.get(row["team"], {("id", row["team"])}):
            key = team, row["league"], row["map"]
            games, wins, last = groups.get(key, (0, 0, row["date"]))
            groups[key] = games + 1, wins + int(bool(row["won"])), max(last, row["date"])
    return [{"team": team, "league": league, "map": name, "date": last, "won": wins > games - wins}
            for (team, league, name), (games, wins, last) in groups.items() if games >= rules["pool"]["min_games"]]


def keep(row: dict, h: dict, rules: dict, ids: set, opp_ids: set | None, since: str | None, unit: str) -> bool:
    if ids is not None and row["team"] not in ids:
        return False
    if opp_ids is not None and row["opp"] not in opp_ids:
        return False
    if h["map"] and row["map"] != h["map"]:
        return False
    if since and row["date"] < since:
        return False
    if unit == "map":
        return True
    rr = rules["rounds"]
    pos_of = {"pistol": rr["pistol_in_half"], "post-pistol": rr["post_pistol_in_half"], "bonus": rr["bonus_in_half"]}
    if h["side"] and row["side"] != h["side"]:
        return False
    if h["half"] and row["half"] != h["half"]:
        return False
    if h["round_type"] and row["pos"] != pos_of[h["round_type"]]:
        return False
    if h["after"] == "pistol_win" and not row["pistol_won"]:
        return False
    if h["after"] == "pistol_loss" and row["pistol_won"] is not False:
        return False
    if h["after"] == "pistol_and_post_pistol_win" and not (row["pistol_won"] and row["post_pistol_won"]):
        return False
    pistol = row["pos"] == rr["pistol_in_half"]
    if h["buy"] and ("pistol" if pistol else buy_type(row["loadout"], rules)) not in h["buy"]:
        return False
    if h["opp_buy"] and ("pistol" if pistol else buy_type(row["opp_loadout"], rules)) not in h["opp_buy"]:
        return False
    if h["planted"] and not row["planted"]:
        return False
    m = h["measure"]["kind"]
    if m in ("site", "plant_time") and not (row["planted"] and row["side"] == "attack"):
        return False
    if m == "fk_weapon" and not row["fk"]:
        return False
    return True


def hit(row: dict, h: dict, rules: dict) -> bool:
    m = h["measure"]
    k = m["kind"]
    pistol = row.get("pos") == rules["rounds"]["pistol_in_half"]
    if k in ("win", "map_win", "map_pool"):
        return row["won"]
    if k == "plant":
        return row["planted"]
    if k == "site":
        return row["site"] == m["site"]
    if k == "first_kill":
        return row["fk"]
    if k == "first_death":
        return row["fd"]
    if k == "fk_weapon":
        return row["fk_weapon"] == m["weapon"]
    if k == "has_weapon":
        return m["weapon"] in row["weapons"]
    if k == "plant_time":
        s = row["plant_s"]
        if s is None:
            return False
        t = rules["time"]
        return s < t["fast_plant_max_s"] if m["window"] == "fast" else s >= t["late_plant_min_s"]
    if k == "buy":
        return ("pistol" if pistol else buy_type(row["loadout"], rules)) in m["buy"]
    if k == "opp_buy":
        return ("pistol" if pistol else buy_type(row["opp_loadout"], rules)) in m["buy"]
    if k == "agents":
        return all(a in row["agents"] for a in m["all"])
    if k == "role_count":
        c = sum(ROLES.get(a) == m["role"] for a in row["agents"])
        return c >= m.get("min", 0) and c <= m.get("max", 5)
    raise ValueError(k)


def wilson(x: int, n: int, z: float) -> tuple[float, float]:
    p = x / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - w), min(1.0, c + w)


def core_stamp(x: int, n: int, claim: dict, base: float | None, rules: dict) -> tuple[str, float | None, float | None]:
    if n < rules["sample_floor"]:
        return "TOO FEW ROUNDS", None, None
    lo, hi = wilson(x, n, rules["interval_z"])
    op = claim["op"]
    if op in ("above_league", "below_league") and base is None:
        return "TOO FEW ROUNDS", lo, hi
    if op == "at_least":
        t = rules["quantifiers"][claim["q"]]
        s = "SUPPORTED" if lo >= t else "CONTRADICTED" if hi < t else "TOO FEW ROUNDS"
    elif op == "at_most":
        t = rules["quantifiers"][claim["q"]]
        s = "SUPPORTED" if hi <= t else "CONTRADICTED" if lo > t else "TOO FEW ROUNDS"
    elif op == "about":
        s = "SUPPORTED" if lo <= claim["value"] <= hi else "CONTRADICTED"
    elif op == "above_league":
        s = "SUPPORTED" if lo > base else "CONTRADICTED" if hi < base else "TOO FEW ROUNDS"
    else:
        s = "SUPPORTED" if hi < base else "CONTRADICTED" if lo > base else "TOO FEW ROUNDS"
    return s, lo, hi


def label(h: dict, data: dict, meta: dict, rules: dict) -> dict:
    if not h["observable"]:
        return {"stamp": "CAN'T OBSERVE", "reason": h["reason"]}
    unit = h["unit"]
    ids = meta["team_ids"].get(h["team"])
    if not ids:
        return {"stamp": "CAN'T OBSERVE", "reason": "team not in the data"}
    opp_ids = meta["team_ids"].get(h["opponent"], set()) if h["opponent"] else None
    last = max((r["date"] for r in data["rows"] if r["team"] in ids), default=None)
    since = (datetime.fromisoformat(last) - timedelta(days=rules["recent_days"])).date().isoformat() if last else None
    table = pool_rows(data["maps"], meta, rules) if unit == "pool" else data["maps"] if unit == "map" else data["rows"]
    if unit == "pool":
        pop = [r for r in table if r["team"] == h["team"] and
               (not h["recent"] or not since or r["date"] >= since)]
    else:
        pop = [r for r in table if keep(r, h, rules, ids, opp_ids, since if h["recent"] else None, unit)]
    x, n = sum(hit(r, h, rules) for r in pop), len(pop)
    leagues = {r["league"] for r in pop}
    bpop = [r for r in table if r["league"] in leagues and
            (unit == "pool" or keep(r, h, rules, None, opp_ids, None, unit))]
    bx, bn = sum(hit(r, h, rules) for r in bpop), len(bpop)
    base = bx / bn if bn else None
    stamp, lo, hi = core_stamp(x, n, h["claim"], base, rules)
    final = stamp
    op = h["claim"]["op"]
    if stamp == "SUPPORTED" and base is not None and ((op == "at_least" and base >= lo) or
                                                      (op == "at_most" and base <= hi)):
        final = "TRUE BUT NOT A TELL"  # the league does it at least as often
    out = {"x": x, "n": n, "rate": round(x / n, 4) if n else None, "lo": lo and round(lo, 4),
           "hi": hi and round(hi, 4), "base_x": bx, "base_n": bn, "base": base and round(base, 4),
           "leagues": sorted(leagues)}
    if not h["recent"] and since:
        rpop = [r for r in pop if r["date"] >= since]
        rx, rn = sum(hit(r, h, rules) for r in rpop), len(rpop)
        rstamp = core_stamp(rx, rn, h["claim"], base, rules)[0]
        out["recent"] = {"since": since, "x": rx, "n": rn, "stamp": rstamp}
        if {stamp, rstamp} == {"SUPPORTED", "CONTRADICTED"}:
            final = "STALE"
    out["stamp"] = final
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rebuild", action="store_true", help="re-read every raw file")
    args = ap.parse_args(argv)
    rules, rules_hash = load_rules()
    meta = load_meta()
    if args.rebuild or not ROWS_CACHE.exists():
        data = extract(meta, rules)
    else:
        data = pickle.loads(ROWS_CACHE.read_bytes())
    items = [json.loads(line) for line in HUNCHES.read_text(encoding="utf-8").splitlines() if line.strip()]
    labels = {it["id"]: [label(h, data, meta, rules) for h in it["hand"]] for it in items}
    stamps = Counter(lab["stamp"] for ls in labels.values() for lab in ls)
    OUT.write_text(json.dumps({
        "made_by": "eval/label_by_count.py", "rules_sha256": rules_hash,
        "hunches_sha256": hashlib.sha256(HUNCHES.read_bytes()).hexdigest(),
        "team_rounds_counted": len(data["rows"]), "team_maps_counted": len(data["maps"]),
        "games_counted": len({r["game"] for r in data["rows"]}), "stamps": dict(stamps), "labels": labels,
    }, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(data['rows'])} team-rounds, {len(data['maps'])} team-maps; stamps {dict(stamps)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
