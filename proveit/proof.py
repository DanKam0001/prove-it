"""Run the product on the real round store and save what it found to proof_results/.

    python -m proveit.proof              # needs local_data/rounds.sqlite
    python -m proveit.proof --no-tests   # skip the pytest run

Writes aggregates and round references only (series, map, round number); never a round table, a team list or a
player name:
- data_scale.json  what is in the store: series, maps and rounds per league, what ingest and derive left out or fixed,
                   and how many positions each map's minimap outline was drawn from;
- demo.json        the example doc checked through the app's own /api/check route, one entry per card, with what
                   /api/minimap drew for it as counts only (rounds placed, points, points on the drawn floor);
- upgrades.json    the same for a doc of ability-cast and economy claims;
- self_scout.json  the same for a rival's notes on Cloud9 (the self-scout: what those notes get right about you);
- second_act.json  the same for the frozen LLM scouting report in eval/second_act/, once one has been made;
- forward.json     `proveit.forward`: verdicts frozen on earlier rounds only, then scored on each team's next series
                   (counts per call and per line, never a series, a date or a team);
- timings.json     how long Check takes on that route: the first call after start-up and repeat calls;
- eval.json        `python -m proveit.eval` (parser and stamps against the hand labels);
- tests.json       the pytest summary, failures included;
- integrity.json   store checks that must come out 0;
- rules.json       the thresholds from rules.md the run used (sample floor, interval, word meanings, buy cut-offs);
- SUMMARY.md       the numbers above on one page. README.md and RESULTS.md quote this file.
"""
from __future__ import annotations

import argparse
import json
import math
import platform
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone

from . import engine, forward, second_act, stamps
from .abilities import OWNER
from . import charts
from .minimap import UNIT
from .config import DB_PATH, PROOF_DIR, ROOT
from .rules import load_rules
from .store.derive import rules_hash

DEMO_DOC = """# G2 Esports
- They are strong on defense.
- They are strong on Ascent.
- They go B after winning the pistol on attack.
- They win most pistol rounds against Cloud9.
- They love to fake A before hitting B.
- Their Sova recons early on attack.
"""
# claims only the ability casts and the previous-round columns can check (rules.md sections 1, 2 and 3b)
UPGRADE_DOC = """# G2 Esports
- Their Sova recons early on attack.
- They smoke in the buy phase on defense.
- Their Viper mollies after the plant.
- They force after losing a round.
- They get a lot of thrifties.
"""
# The self-scout: lines a rival might write about Cloud9, read the other way round (what they get right about you).
SELF_DOC = """# Cloud9
- Their Breach uses Fault Line early on attack.
- Their Sova recons early on defense.
- They are strong on attack.
- They go B on attack.
- They always have an Operator on defense.
- They save after losing the pistol.
- They win the pistol on defense.
- They fake A then hit B on Lotus.
"""
REPEATS = 10
TWO_SESSION_FILES = ("2855006", "2890336", "2885343")  # FIELDS.md: one series file, two GRID sessions
FIELDS_CHECK_SERIES = "2972913"

# Each must count 0 rows; the SQL is saved beside the count so a reader can rerun it.
INTEGRITY = {
    "rounds_without_exactly_one_winner":
        "SELECT count(*) FROM (SELECT game_id, round_num FROM team_rounds GROUP BY game_id, round_num "
        "HAVING count(*) <> 2 OR sum(won) <> 1)",
    "team_rounds_without_a_side": "SELECT count(*) FROM team_rounds WHERE side NOT IN ('attack', 'defense')",
    "plants_without_a_site": "SELECT count(*) FROM team_rounds WHERE planted = 1 AND site IS NULL",
    "maps_whose_rounds_do_not_add_up":
        "SELECT count(*) FROM team_maps m LEFT JOIN (SELECT game_id, team_id, sum(won) AS w FROM team_rounds "
        "GROUP BY game_id, team_id) r USING (game_id, team_id) WHERE r.w IS NULL OR m.rounds_won <> r.w",
    "maps_without_one_winner":
        "SELECT count(*) FROM (SELECT game_id FROM team_maps GROUP BY game_id HAVING count(*) <> 2 OR sum(won) <> 1)",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write(name: str, obj) -> None:
    PROOF_DIR.mkdir(exist_ok=True)
    (PROOF_DIR / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8",
                                  newline="\n")
    print(f"wrote proof_results/{name}")


# ---------------------------------------------------------------- the store

def data_scale(con) -> dict:
    one = lambda sql, p=(): engine.run(con, sql, p)[0][0]  # noqa: E731
    meta = dict(engine.run(con, "SELECT key, value FROM store_meta"))
    leagues = {}
    for lg, series in engine.run(con, "SELECT league, count(*) FROM series GROUP BY league ORDER BY league"):
        leagues[lg] = {"series": series,
                       "maps": one("SELECT count(*) FROM team_maps WHERE league = ?", (lg,)) // 2,
                       "rounds": one("SELECT count(*) FROM team_rounds WHERE league = ?", (lg,)) // 2,
                       "teams": one("SELECT count(DISTINCT team_id) FROM team_maps WHERE league = ?", (lg,))}
    notes = {}
    for (note,) in engine.run(con, "SELECT note FROM ingest_log WHERE note <> ''"):
        for part in note.split(";"):
            key = re.sub(r":\s*\d+$", "", part.strip())
            num = re.search(r":\s*(\d+)$", part.strip())
            d = notes.setdefault(key, {"series": 0, "rounds": 0})
            d["series"] += 1
            d["rounds"] += int(num.group(1)) if num else 0
    ids = lambda k: [x for x in (meta.get(k) or "").split(",") if x]  # noqa: E731
    present = {s: bool(one("SELECT count(*) FROM series WHERE series_id = ?", (s,))) for s in TWO_SESSION_FILES}
    return {
        "made_by": "python -m proveit.proof", "made_at": _now(),
        "store": {"rules_sha256": meta.get("rules_sha256"), "derived_at": meta.get("derived_at")},
        "series": one("SELECT count(*) FROM series"),
        "series_ingested_ok": one("SELECT count(*) FROM ingest_log WHERE status = 'ok'"),
        # the starter README: GRID invalidated 2855902, its feed has no match data and meta/games.csv no rows
        "series_without_games": [r[0] for r in engine.run(
            con, "SELECT series_id FROM series WHERE series_id NOT IN (SELECT series_id FROM games) ORDER BY 1")],
        "games": {"in_feed": one("SELECT count(*) FROM games"), "valid": one("SELECT count(*) FROM games WHERE valid = 1"),
                  "marked_invalid_by_grid": one("SELECT count(*) FROM games WHERE valid = 0"),
                  "series_with_every_game_invalid":
                      one("SELECT count(*) FROM (SELECT series_id FROM games GROUP BY 1 HAVING sum(valid) = 0)")},
        "maps_counted": int(meta["team_maps"]) // 2,
        "maps_dropped_impossible_score": len(ids("maps_score_impossible")),
        "maps_renumbered": len(ids("maps_renumbered")),
        "rounds_in_feed": one("SELECT count(*) FROM rounds"),
        "rounds_counted": int(meta["team_rounds"]) // 2,
        "team_rounds": int(meta["team_rounds"]),
        "team_maps": int(meta["team_maps"]),
        "kills": one("SELECT count(*) FROM kills"),
        "plants": one("SELECT count(*) FROM team_rounds WHERE planted = 1"),
        "teams": one("SELECT count(DISTINCT team_id) FROM team_maps"),
        "leagues": leagues,
        "dates_utc": {"first_series": one("SELECT min(scheduled_start) FROM series"),
                      "last_series": one("SELECT max(scheduled_start) FROM series")},
        "ingest_notes": notes,
        "two_session_files_present": present,
        "fields_check_series": {"series_id": FIELDS_CHECK_SERIES,
                                "maps": one("SELECT count(*) FROM team_maps WHERE series_id = ?",
                                            (FIELDS_CHECK_SERIES,)) // 2,
                                "rounds": one("SELECT count(*) FROM team_rounds WHERE series_id = ?",
                                              (FIELDS_CHECK_SERIES,)) // 2},
        "ability_casts": cast_scale(con),
        # positions (kills and buy-phase casts) behind each map's outline; the outline itself stays in the store
        "map_frames": {m: json.loads(f)["positions"]
                       for m, f in engine.run(con, "SELECT map, frame FROM map_frames ORDER BY map")},
    }


def cast_scale(con) -> dict:
    """The ability supplement as the store holds it (FIELDS.md, "Ability casts")."""
    one = lambda sql: engine.run(con, sql)[0][0]  # noqa: E731
    left_out: dict[str, int] = {}
    for (note,) in engine.run(con, "SELECT note FROM cast_log"):
        for why, n in json.loads(note).items():
            left_out[why] = left_out.get(why, 0) + n
    left_out.pop("kept", None)
    t = sorted(r[0] for r in con.execute("SELECT t_s FROM casts"))  # too slow for engine.run's time limit
    at = lambda q: t[min(len(t) - 1, int(q * len(t)))]  # noqa: E731
    seen = {r[0] for r in engine.run(con, "SELECT DISTINCT ability FROM casts")}
    return {
        "kept": len(t), "left_out": dict(sorted(left_out.items())),
        "series": one("SELECT count(DISTINCT series_id) FROM casts"),
        "games": one("SELECT count(DISTINCT game_id) FROM casts"),  # invalid games included
        "maps_counted_with_casts":
            one("SELECT count(*) FROM team_maps WHERE game_id IN (SELECT DISTINCT game_id FROM casts)") // 2,
        "team_rounds_in_games_with_casts":
            one("SELECT count(*) FROM team_rounds WHERE game_id IN (SELECT DISTINCT game_id FROM casts)"),
        "share_reported_by_grid": one("SELECT round(avg(in_grid), 4) FROM casts"),
        "share_in_buy_phase": round(sum(x < 0 for x in t) / len(t), 3) if t else None,
        "t_s": {"min": t[0], "p1": at(.01), "p10": at(.1), "median": at(.5), "p90": at(.9), "p99": at(.99),
                "max": t[-1]} if t else None,
        "abilities_never_cast": sorted(set(OWNER) - seen),
        "ids_not_in_abilities_py": sorted(seen - set(OWNER)),
        "abilities_in_more_than_one_slot": [r[0] for r in engine.run(
            con, "SELECT ability FROM casts GROUP BY ability HAVING count(DISTINCT slot) > 1 ORDER BY 1")],
    }


def integrity(con) -> dict:
    return {"made_by": "python -m proveit.proof", "made_at": _now(), "expect": 0,
            "checks": {k: {"rows": engine.run(con, sql)[0][0], "sql": sql} for k, sql in INTEGRITY.items()}}


def rules_in_force() -> dict:
    """The thresholds the checks above ran with, as rules.py read them from rules.md."""
    r = load_rules()
    lo, _ = stamps.wilson(20, 20, r.z)
    return {"made_by": "python -m proveit.proof", "made_at": _now(), "rules_sha256": rules_hash(),
            "sample_floor": r.sample_floor, "interval_z": r.z,
            "interval_level": round(math.erf(r.z / math.sqrt(2)), 3), "recent_days": r.recent_days,
            "quantifiers": r.quantifiers,
            "buy_loadout": {"eco_below": r.eco_max, "semi_eco_below": r.semi_eco_max, "full_from": r.full_min},
            "plant_s": {"fast_before": r.fast_plant_max_s, "late_from": r.late_plant_min_s},
            "wilson_lo_20_of_20": round(lo, 3)}


# ---------------------------------------------------------------- the product

def _ref(row: dict) -> dict:
    """A round (or map) by reference only."""
    return {"series_id": row.get("series_id"), "map": row.get("map"), "round": row.get("round_num"),
            "hit": bool(row.get("hit"))}


def _card(c: dict) -> dict:
    keep = ("id", "line", "call", "stamp", "core_stamp", "headline", "scope", "asserts", "x", "n", "rate", "lo", "hi",
            "base", "base_x", "base_n", "why", "reason", "what", "message", "prepare", "unit", "ms")
    out = {k: c[k] for k in keep if k in c}
    out["reading"] = c.get("reading")
    if c.get("recent"):
        out["recent"] = {k: c["recent"].get(k) for k in ("since", "x", "n", "stamp")}
    if "rounds" in c:
        out["counted"] = [_ref(r) for r in c["rounds"]]
        out["counted_hits"] = sum(r["hit"] for r in out["counted"])
    return out


def _drawn(m: dict) -> dict:
    """What a card's minimap drew, as counts only: no outline, point or coordinate."""
    if not m["maps"]:
        return {"why": m["why"]}
    points = [p for x in m["maps"] for p in x["points"]]
    on = 0
    for x in m["maps"]:
        floor = {(int(a) // UNIT + i, int(b) // UNIT)
                 for a, b, w in re.findall(r"M(\d+) (\d+)h(\d+)", x["path"]) for i in range(int(w) // UNIT)}
        on += sum((int(p[0] // UNIT), int(p[1] // UNIT)) in floor for p in x["points"])
    return {"what": m["what"], "rounds": m["n"], "rounds_placed": m["placed"], "points": len(points),
            "points_where_it_held": sum(p[2] for p in points), "points_on_drawn_floor": on,
            "maps": [{"map": x["map"], "rounds": x["rounds"], "rounds_placed": x["placed"]} for x in m["maps"]]}


def run_product() -> tuple[dict, dict, dict, dict, dict]:
    """Start the app as `python -m proveit.app` does, then call its routes.

    Returns health, demo, timings, upgrades and the self-scout."""
    from fastapi.testclient import TestClient

    from . import app as appmod
    from .parse import parse_doc

    t0 = time.perf_counter()
    teams, players = appmod.known_names()
    parse_doc("", known_teams=teams, known_players=players)  # the same warm-up as app.main()
    start_ms = round((time.perf_counter() - t0) * 1000, 1)

    client = TestClient(appmod.app)
    health = client.get("/api/health").json()
    calls = []
    first = None
    for i in range(REPEATS + 1):
        t = time.perf_counter()
        res = client.post("/api/check", json={"text": DEMO_DOC}).json()
        wall = round((time.perf_counter() - t) * 1000, 1)
        calls.append({"server_ms": res.get("ms"), "parse_ms": res.get("parse_ms"), "round_trip_ms": wall})
        first = first or res
    empty = client.post("/api/check", json={"text": "   "}).json()
    up = client.post("/api/check", json={"text": UPGRADE_DOC}).json()
    me = client.post("/api/check", json={"text": SELF_DOC}).json()

    def doc_out(doc, res):
        cards = []
        for c in res.get("cards", []):
            cards.append(_card(c))
            if c.get("n") is not None and c["stamp"] not in ("CAN'T OBSERVE", "DATA ERROR"):  # as app.js asks
                drawn = client.post("/api/minimap", json={"id": c["id"], "line": c["line"],
                                                          "reading": c["reading"]}).json()
                cards[-1]["minimap"] = _drawn(drawn)
                if charts.wanted(c):  # the binned chart the hosted copy shows for this card: its counts only
                    cards[-1]["chart"] = charts.counts(charts.chart_of(drawn))
        return {"made_by": "python -m proveit.proof (POST /api/check, POST /api/minimap)", "made_at": _now(),
                "doc": doc, "error": res.get("error"), "cards": cards,
                "stamps": [c["stamp"] for c in res.get("cards", [])]}

    demo = {**doc_out(DEMO_DOC, first),
            "empty_paste": {"message": empty.get("message"), "cards": len(empty.get("cards", []))}}
    upgrades = doc_out(UPGRADE_DOC, up)
    self_scout = {**doc_out(SELF_DOC, me), "calls": [c.get("call") for c in me.get("cards", [])],
                  "self_prepare": [c.get("self_prepare") for c in me.get("cards", [])]}
    repeat = calls[1:]
    timings = {"made_by": "python -m proveit.proof", "made_at": _now(),
               "machine": {"python": platform.python_version(), "system": platform.system(),
                           "processor": platform.processor()},
               "lines": len([ln for ln in DEMO_DOC.splitlines() if ln.strip()]),
               "cards": len(demo["cards"]),
               "start_up_ms": start_ms,
               "first_check": calls[0],
               "repeat_checks": {"calls": len(repeat),
                                 "server_ms_median": round(statistics.median(c["server_ms"] for c in repeat), 1),
                                 "server_ms_max": max(c["server_ms"] for c in repeat),
                                 "round_trip_ms_median": round(statistics.median(c["round_trip_ms"] for c in repeat), 1)},
               "calls": calls}
    return health, demo, timings, upgrades, self_scout


def run_eval() -> dict:
    from . import eval as ev

    code = ev.main(["--out", str(PROOF_DIR / "eval.json")])
    return {"exit_code": code}


def run_tests() -> dict:
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    t = time.perf_counter()
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
    summary = lines[-1] if lines else ""
    counts = {k: int(v) for v, k in re.findall(r"(\d+) (passed|failed|error|errors|skipped)", summary)}
    failed = [ln for ln in lines if ln.startswith(("FAILED", "ERROR"))]
    return {"made_by": "python -m pytest -q", "made_at": _now(), "exit_code": p.returncode, "summary": summary,
            "counts": counts, "failures": failed, "seconds": round(time.perf_counter() - t, 1)}


# ---------------------------------------------------------------- one page

def _pct(x, n) -> str:
    return f"{x}/{n} ({100 * x / n:.1f}%)" if n else f"{x}/{n}"


def _card_rows(cards: list[dict]) -> list[str]:
    out = ["| Line | Stamp | x of n | Rate | 90% interval | League rate |", "|---|---|---:|---:|---:|---:|"]
    for c in cards:
        unit = {"pool": "pool maps", "map": "maps"}.get(c.get("unit"), "rounds")
        if c.get("n"):
            base = f"{c['base']:.3f} ({c['base_x']} of {c['base_n']})" if c.get("base") is not None else ""
            interval = f"{c['lo']:.3f}-{c['hi']:.3f}" if c.get("lo") is not None else ""
            out.append(f"| {c['line']} | {c['stamp']} | {c['x']} of {c['n']} {unit}"
                       f" | {c['rate']:.3f} | {interval} | {base} |")
        elif "n" in c:
            out.append(f"| {c['line']} | {c['stamp']} | 0 of 0 {unit} | | | |")
        else:
            out.append(f"| {c['line']} | {c['stamp']} | | | | {c.get('reason') or c.get('message') or ''} |")
    return out


def self_rows(me: dict) -> list[str]:
    """The self-scout section: each line of a rival's notes on Cloud9, its call and what the rival can read from it."""
    team = me["doc"].splitlines()[0].lstrip("# ").strip()
    calls = {}
    for c in me["calls"]:
        calls[c] = calls.get(c, 0) + 1
    out = [f"## Self-scout: a rival's notes on {team} (self_scout.json)", "",
           "The same /api/check, with each action worded for the team the notes are about. Calls: "
           + ", ".join(f"{k} {v}" for k, v in calls.items()) + ".", "",
           "| Line | Call | x of n | What a rival can read from it |", "|---|---|---:|---|"]
    for c, call, said in zip(me["cards"], me["calls"], me["self_prepare"]):
        xn = f"{c['x']} of {c['n']}" if c.get("n") else ""
        out.append(f"| {c['line']} | {call} | {xn} | {said} |")
    return out + [""]


def forward_rows(fwd: dict) -> list[str]:
    s, p = fwd["sheet"], fwd["public"]

    def pc(t):
        return _pct(t["held"], t["lines"]) if t["lines"] else "0 of 0"
    out = ["## Forward test: did the calls hold next series? (forward.json)", "", fwd["rule"], "",
           f"- The sheet ({s['lines']} fixed lines, every one of {s['teams']} teams, frozen before each series it "
           f"played; {s['checks']} checks): {fwd['headline']}.",
           f"- Calls right (PLAN FOR IT held, or WRONG did not): {pc(s['calls_right'])}. PLAN FOR IT lines said "
           f"{round(100 * s['plan_said_vs_next']['said'])}% on average and the next series gave "
           f"{round(100 * s['plan_said_vs_next']['next'])}% ({s['plan_said_vs_next']['lines']} lines with a rate).",
           "", "| Call | Lines | Held next series | The same lines on any team |", "|---|---:|---:|---:|"]
    for call in stamps.CALL_ORDER:
        t = s["by_call"].get(call)
        if t:
            out.append(f"| {call} | {t['lines']} | {pc(t)} | {round(100 * t['same_lines'])}% |")
    out += ["", "| Line | Raw (every team) | PLAN FOR IT | WRONG |", "|---|---:|---:|---:|"]
    out += [f"| {x['line']} | {pc(x['raw'])} | {pc(x['plan'])} | {pc(x['wrong'])} |" for x in s["per_line"]]
    sk = p["skipped"]
    out += ["", f"- Published pundit lines in eval/hunches.jsonl, frozen the day after they were published: "
            f"{p['raw']['lines']} could be scored; {fwd['public_headline']}. Calls right {pc(p['calls_right'])}. "
            f"Too few to score a call on. Not scored: " + "; ".join(f"{k} {v}" for k, v in sk.items()) + ".", ""]
    return out


def summary_md(scale: dict, health: dict, demo: dict, timings: dict, ev: dict | None, tests: dict | None,
               integ: dict, rules: dict, upgrades: dict, act: dict | None = None, fwd: dict | None = None,
               self_scout: dict | None = None) -> str:
    out = ["# Proof results", "",
           f"Made by `python -m proveit.proof` on {scale['made_at']} (UTC). Every number below is copied from the "
           "JSON file named in its section heading.", ""]
    out += ["## Data scale (data_scale.json)", "",
            f"- {scale['series']} VALORANT series listed, {scale['series_ingested_ok']} ingested. "
            f"{scale['maps_counted']} maps and {scale['rounds_counted']} rounds counted "
            f"({scale['team_rounds']} team-rounds), {scale['kills']} kills, {scale['plants']} plants, "
            f"{scale['teams']} team ids.",
            f"- Dates (UTC): {scale['dates_utc']['first_series']} to {scale['dates_utc']['last_series']}.",
            f"- Games GRID marked invalid and left out: {scale['games']['marked_invalid_by_grid']} of "
            f"{scale['games']['in_feed']}, in {scale['games']['series_with_every_game_invalid']} series where every "
            f"game is invalid. Series with no games at all (GRID invalidated them): "
            f"{', '.join(scale['series_without_games']) or 'none'}.",
            f"- Maps dropped because the round winners do not add up to a legal score: "
            f"{scale['maps_dropped_impossible_score']}. Maps whose GRID round numbers skip and were renumbered in "
            f"play order: {scale['maps_renumbered']}.", "",
            "| League | Series | Maps | Rounds | Teams |", "|---|---:|---:|---:|---:|"]
    out += [f"| {lg} | {d['series']} | {d['maps']} | {d['rounds']} | {d['teams']} |"
            for lg, d in scale["leagues"].items()]
    out += ["", "Ingest notes: " + "; ".join(f"{k}: {v['series']} series" + (f", {v['rounds']} rounds" if v["rounds"]
                                                                              else "")
                                           for k, v in scale["ingest_notes"].items()), ""]
    out += ["## Store integrity (integrity.json)", "", "| Check | Rows (expect 0) |", "|---|---:|"]
    out += [f"| {k.replace('_', ' ')} | {v['rows']} |" for k, v in integ["checks"].items()]
    q, b = rules["quantifiers"], rules["buy_loadout"]
    out += ["", "## Rules in force (rules.json)", "",
            f"- Sample floor: {rules['sample_floor']}. Interval: Wilson, {rules['interval_level'] * 100:g}% "
            f"(z = {rules['interval_z']}); 20 of 20 gives a lower bound of {rules['wilson_lo_20_of_20']}.",
            "- Word meanings: " + ", ".join(f"{k.replace('_', ' ')} {v:g}" for k, v in q.items()) + ".",
            f"- Buy (team loadout value): eco below {b['eco_below']}, semi-eco below {b['semi_eco_below']}, full from "
            f"{b['full_from']}. Plants: fast before {rules['plant_s']['fast_before']:g} s, late from "
            f"{rules['plant_s']['late_from']:g} s. Recent window: {rules['recent_days']} days."]
    out += ["", "## Demo doc through /api/check (demo.json)", "",
            f"Health: `{json.dumps(health)}`", ""]
    out += _card_rows(demo["cards"])
    out += ["", f"Empty paste: {demo['empty_paste']['cards']} cards, message \"{demo['empty_paste']['message']}\".", ""]
    ac = scale["ability_casts"]
    out += ["## Ability-cast and economy claims through /api/check (upgrades.json)", "",
            f"- Ability casts in the store: {ac['kept']} from {ac['series']} series and {ac['games']} games (invalid "
            f"ones included). Counted maps with casts: {ac['maps_counted_with_casts']} of {scale['maps_counted']}; "
            f"team-rounds in them: {ac['team_rounds_in_games_with_casts']} of {scale['team_rounds']}. "
            "Left out: " + "; ".join(f"{k}: {v}" for k, v in ac["left_out"].items()) + ".",
            f"- Cast in the buy phase: {ac['share_in_buy_phase']}. Also in GRID's own feed: "
            f"{ac['share_reported_by_grid']}. Never cast in any file: {', '.join(ac['abilities_never_cast'])}.", ""]
    out += _card_rows(upgrades["cards"]) + [""]
    if self_scout:
        out += self_rows(self_scout)
    mf = scale["map_frames"]
    out += ["## Minimap per card (demo.json, upgrades.json)", "",
            f"- Outlines in the store: {len(mf)} maps, each drawn from {min(mf.values(), default=0)} to "
            f"{max(mf.values(), default=0)} kill and buy-phase cast positions (data_scale.json, map_frames).", "",
            "| Line | What is drawn | Rounds placed | Points (claim held) | On the drawn floor | Maps |",
            "|---|---|---:|---:|---:|---:|"]
    for c in demo["cards"] + upgrades["cards"]:
        m = c.get("minimap")
        if m and "why" in m:
            out.append(f"| {c['line']} | {m['why']} | | | | |")
        elif m:
            out.append(f"| {c['line']} | {m['what']} | {m['rounds_placed']} of {m['rounds']} | {m['points']} "
                       f"({m['points_where_it_held']}) | {m['points_on_drawn_floor']} of {m['points']} | "
                       f"{len(m['maps'])} |")
        else:
            out.append(f"| {c['line']} | not drawn ({c['stamp']}) | | | | |")
    out.append("")
    out += ["## The LLM scouting report, stamped line by line (second_act.json)", ""]
    if act:
        out += [f"Written by {act['model']} on {act['generated_on']} from `{act['prompt_file']}` ({act['how']}); "
                "pasted as written. Stamps: " + ", ".join(f"{k} {v}" for k, v in act["stamps"].items()) + ".", ""]
        out += _card_rows(act["cards"]) + [""]
    else:
        out += [f"No frozen report yet: `{second_act.REPORT.relative_to(ROOT).as_posix()}` does not exist "
                "(`python -m proveit.second_act --help`).", ""]
    if fwd:
        out += forward_rows(fwd)
    r = timings["repeat_checks"]
    out += ["## Check timings (timings.json)", "",
            f"- Start-up (name tables and grammar): {timings['start_up_ms']} ms.",
            f"- First Check of the {timings['lines']}-line doc: {timings['first_check']['server_ms']} ms in the server, "
            f"{timings['first_check']['round_trip_ms']} ms round trip.",
            f"- Next {r['calls']} Checks: median {r['server_ms_median']} ms in the server (max {r['server_ms_max']} ms), "
            f"median {r['round_trip_ms_median']} ms round trip.", ""]
    if ev:
        p, s = ev["parse"], ev["stamp"]
        out += ["## Parser and stamps against the hand labels (eval.json)", "", ev["note"], ""]
        for src in ("all", "public", "constructed"):
            pp = p[src]
            ss = s[src]
            out.append(f"- {src}: lines parsed right {_pct(pp['lines_right'], pp['lines'])}; readings matched "
                       f"{pp['readings_matched']} of {pp['hand_readings']} hand readings ({pp['parsed_readings']} "
                       f"parsed); stamps agree {_pct(ss['agree'], ss['labels'])} vs always-SUPPORTED "
                       f"{_pct(ss['baseline'], ss['labels'])}.")
        evl = ev["engine_vs_labels"]
        out += [f"- Store vs raw-feed counts on the hand readings: {evl['identical']} of {evl['readings']} identical.",
                f"- Lines the parser gets wrong: {', '.join(m['id'] for m in ev['misses'])}.",
                "- Stamps that disagree with the label (line#reading: label -> stamp given): "
                + "; ".join(f"{m['id']}#{m['reading']}: {m['label']} -> {m['got']}" for m in ev["stamp_misses"]) + ".",
                f"- Cold run (parse + check every line): {ev['cold_run']['total_s']} s; this run "
                f"{'used the cache' if ev['cache']['used'] else 'was cold'}: {ev['this_run_s']} s.", ""]
    if tests:
        out += ["## Tests (tests.json)", "", f"`{tests['summary']}` (exit code {tests['exit_code']})."]
        out += [f"- {f}" for f in tests["failures"]]
        out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-tests", action="store_true", help="do not run pytest")
    a = ap.parse_args(argv)
    if not DB_PATH.exists():
        print(f"No round store at {DB_PATH}. Build it first:\n  python -m proveit.store.ingest\n"
              "  python -m proveit.store.derive", file=sys.stderr)
        return 2
    con = engine.connect()
    try:
        scale, integ = data_scale(con), integrity(con)
        fwd = {"made_by": "python -m proveit.proof (proveit.forward)", "made_at": _now(), **forward.run(con)}
    finally:
        con.close()
    _write("forward.json", fwd)
    rules = rules_in_force()
    _write("data_scale.json", scale)
    _write("integrity.json", integ)
    _write("rules.json", rules)
    health, demo, timings, upgrades, self_scout = run_product()
    demo["health"] = health
    _write("demo.json", demo)
    _write("upgrades.json", upgrades)
    _write("self_scout.json", self_scout)
    _write("timings.json", timings)
    act = None
    if second_act.REPORT.exists():
        try:
            act = second_act.check()
            _write("second_act.json", act)
        except second_act.ActError as e:
            print(e, file=sys.stderr)
    code = run_eval()["exit_code"]
    ev = json.loads((PROOF_DIR / "eval.json").read_text(encoding="utf-8")) if code == 0 else None
    tests = None
    if not a.no_tests:
        tests = run_tests()
        _write("tests.json", tests)
    elif (PROOF_DIR / "tests.json").exists():
        tests = json.loads((PROOF_DIR / "tests.json").read_text(encoding="utf-8"))
    (PROOF_DIR / "SUMMARY.md").write_text(summary_md(scale, health, demo, timings, ev, tests, integ, rules, upgrades,
                                                     act, fwd, self_scout), encoding="utf-8", newline="\n")
    print("wrote proof_results/SUMMARY.md")
    bad = [k for k, v in integ["checks"].items() if v["rows"]]
    if bad:
        print("integrity checks with rows: " + ", ".join(bad), file=sys.stderr)
    return 0 if code == 0 and not bad and (tests is None or tests["exit_code"] == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
