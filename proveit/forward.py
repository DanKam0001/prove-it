"""The forward test: freeze each verdict on the rounds played before a day, then count the team's next series.

    python -m proveit.forward     # -> proof_results/forward.json (python -m proveit.proof runs it too)

Two sets of lines, both fixed before the run:
- SHEET, below: 19 common scouting lines, written once and run for every team in the store. Each time a line had
  rounds to count in one of the team's series, its verdict is frozen on the rounds played before that series' day
  (the team's and the league's), then the line is counted on that series alone.
- PUBLIC: the lines in eval/hunches.jsonl that an outlet published on a known day. Each is frozen on the rounds up
  to the day it was published, then counted on the team's first later series that had rounds for it.

A line held in a series when its rate there is on its own side: at least the word's rate for "usually" or "always",
at most it for "rarely" or "never", above (below) the league rate it was frozen with for "strong" ("weak").
Quoted percentages ("won 47.92% of their pistols") and map-pool lines are left out: they describe rounds already
played rather than call the next series. Only counts leave this module: no round, series id or match date.
"""
from __future__ import annotations

import json
import sys
from bisect import bisect_left
from collections import defaultdict
from datetime import date, timedelta

from . import engine, stamps
from .config import ROOT
from .rules import Rules, load_rules

HUNCHES = ROOT / "eval" / "hunches.jsonl"
SHEET = (
    "They go A on attack.",
    "They go B on attack.",
    "They go B after winning the pistol on attack.",
    "They win most pistol rounds.",
    "They win the bonus round.",
    "They win anti-eco rounds.",
    "They are strong on attack.",
    "They are strong on defense.",
    "They are strong on Ascent.",
    "They rarely win retakes.",
    "They get the first kill on attack.",
    "They get the first kill on defense.",
    "They open with the Operator on defense.",
    "They always have an Operator on defense.",
    "Their Sova recons early on attack.",
    "They plant fast on attack.",
    "They plant late on attack.",
    "They force buy after losing the pistol.",
    "They save after losing the pistol.",
)
CALLS = stamps.CALL_ORDER
RULE = ("Frozen on the rounds played before the day, the team's and the league's; counted on the next series alone. "
        "Held = the next series' rate is on the line's own side: at least the word's rate for usually/always, at "
        "most it for rarely/never, above (below) the frozen league rate for strong (weak).")


class ForwardError(Exception):
    pass


def held(claim: dict, x: int, n: int, base: float | None, rules: Rules) -> bool | None:
    """Did the line hold on these rounds? None when the line makes no call on them."""
    if not n:
        return None
    rate, op = x / n, claim["op"]
    if op == "at_least":
        return rate >= stamps.target(claim, rules)
    if op == "at_most":
        return rate <= stamps.target(claim, rules)
    if base is not None and op in ("above_league", "below_league"):
        return rate > base if op == "above_league" else rate < base
    return None


def callable_reading(r: dict) -> bool:
    return bool(r.get("observable", True)) and r.get("unit", "round") != "pool" and r["claim"]["op"] != "about"


def sheet_readings(con) -> list[tuple[str, dict]]:
    """The sheet as the product reads it, under the first team name in the store (swapped for each team later)."""
    from .parse import parse_doc

    teams, players = engine.known_names(con)
    if not teams:
        raise ForwardError("the store has no teams")
    out = []
    for item in parse_doc(f"# {teams[0]}\n" + "\n".join(f"- {ln}" for ln in SHEET), known_teams=teams,
                          known_players=players):
        rs = [r for r in item["readings"] if callable_reading(r)]
        if len(rs) != 1:
            raise ForwardError(f"the sheet line {item['line']!r} no longer reads as one callable claim")
        out.append((item["line"], rs[0]))
    return out


# ---------------------------------------------------------------- frozen verdicts, fast

class _Line:
    """One reading over every team: prefix counts so the verdict before any day is a few lookups.
    It gives exactly what engine.check(..., before=day) gives (tests/test_forward.py holds it to that)."""

    def __init__(self, con, reading: dict, team_days: dict[str, list[str]], rules: Rules):
        if reading.get("recent") or reading.get("unit", "round") == "pool":
            raise ForwardError("the fast path takes whole-history round and map lines only")
        self.reading, self.rules, self.team_days = reading, rules, team_days
        rows = engine.run(con, f"SELECT team, league, played_on, series_id, hit FROM ({engine.build_sql(reading)}) "
                               "ORDER BY played_on, series_id, game_id")
        self.teams: dict[str, dict] = defaultdict(lambda: {"days": [], "cx": [0], "leagues": {}, "series": {}})
        league_days: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
        for r in rows:
            hit = int(bool(r["hit"]))
            t = self.teams[r["team"]]
            t["leagues"].setdefault(r["league"], len(t["days"]))
            t["series"].setdefault(r["series_id"], [r["played_on"], 0, 0])
            t["series"][r["series_id"]][1] += hit
            t["series"][r["series_id"]][2] += 1
            t["days"].append(r["played_on"])
            t["cx"].append(t["cx"][-1] + hit)
            d = league_days[r["league"]][r["played_on"]]
            d[0] += hit
            d[1] += 1
        self.leagues = {}
        for lg, days in league_days.items():
            ks = sorted(days)
            cx, cn = [0], [0]
            for k in ks:
                cx.append(cx[-1] + days[k][0])
                cn.append(cn[-1] + days[k][1])
            self.leagues[lg] = (ks, cx, cn)

    def _league(self, lg: str, day: str) -> tuple[int, int]:
        ks, cx, cn = self.leagues[lg]
        i = bisect_left(ks, day)
        return cx[i], cn[i]

    def frozen(self, team: str, day: str) -> dict:
        """The verdict on the morning of `day`, as engine.check(reading, before=day) gives it."""
        claim, rules = self.reading["claim"], self.rules
        t = self.teams.get(team) or {"days": [], "cx": [0], "leagues": {}}
        k = bisect_left(t["days"], day)
        tdays = self.team_days.get(team, [])
        j = bisect_left(tdays, day)
        last = tdays[j - 1] if j else None
        since = (date.fromisoformat(last) - timedelta(days=rules.recent_days)).isoformat() if last else None
        lo_k = bisect_left(t["days"], since, 0, k) if since else 0
        x, n = t["cx"][k], k
        leagues = sorted(lg for lg, first in t["leagues"].items() if first < k)
        base_x = base_n = 0
        for lg in leagues:
            bx, bn = self._league(lg, day)
            base_x, base_n = base_x + bx, base_n + bn
        base = base_x / base_n if base_n else None
        stamp, lo, hi, _ = stamps.core(x, n, claim, base, rules)
        recent_stamp = None
        if since:
            rx, rn = t["cx"][k] - t["cx"][lo_k], k - lo_k
            if rn >= rules.sample_floor and rn < n:
                recent_stamp = stamps.core(rx, rn, claim, base, rules)[0]
        final = stamps.final(stamp, lo, hi, claim, base, recent_stamp)
        return {"stamp": final, "call": stamps.call(final), "x": x, "n": n, "base": base}

    def series(self, team: str) -> list[tuple[str, int, int]]:
        """(day, hits, rounds) for each of the team's series that had rounds for this line, in order."""
        return list((self.teams.get(team) or {"series": {}})["series"].values())


def _team_days(con) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    for r in engine.run(con, "SELECT team, played_on FROM team_rounds GROUP BY team, played_on ORDER BY team, played_on"):
        out[r["team"]].append(r["played_on"])
    return dict(out)


# ---------------------------------------------------------------- tallies

def _blank() -> dict:
    return {"lines": 0, "held": 0}


def _add(t: dict, ok: bool) -> None:
    t["lines"] += 1
    t["held"] += int(ok)


def _pct(t: dict) -> float | None:
    return round(t["held"] / t["lines"], 3) if t["lines"] else None


def _finish(by_call: dict, raw: dict, said: list[float], happened: list[float]) -> dict:
    by = {c: {**by_call[c], "share": _pct(by_call[c])} for c in CALLS if by_call[c]["lines"]}
    plan, wrong = by_call[stamps.PLAN], by_call[stamps.WRONG]
    right = plan["held"] + (wrong["lines"] - wrong["held"])
    return {"raw": {**raw, "share": _pct(raw)}, "by_call": by,
            "calls_right": {"lines": plan["lines"] + wrong["lines"], "held": right,
                            "share": _pct({"lines": plan["lines"] + wrong["lines"], "held": right})},
            "plan_said_vs_next": {"lines": len(said),
                                  "said": round(sum(said) / len(said), 3) if said else None,
                                  "next": round(sum(happened) / len(happened), 3) if happened else None}}


def run_sheet(con, rules: Rules | None = None) -> dict:
    """Every sheet line, every team, every series in which the line had rounds: frozen the day before, then counted.
    Beside each call's share sits `same_lines`: what the same lines held across every team and series, weighted the
    way the call's lines are. It answers "is the call more than knowing how common the habit is?"."""
    rules = rules or load_rules()
    team_days = _team_days(con)
    by_call, raw = defaultdict(_blank), _blank()
    said, happened, per_line, teams, seen = [], [], [], set(), []
    for i, (line, reading) in enumerate(sheet_readings(con)):
        lt = _Line(con, reading, team_days, rules)
        mine = {"line": line, "raw": _blank(), "plan": _blank(), "wrong": _blank()}
        for team in sorted(lt.teams):
            for day, sx, sn in lt.series(team):
                v = lt.frozen(team, day)
                ok = held(reading["claim"], sx, sn, v["base"], rules)
                if ok is None:
                    continue
                teams.add(team)
                seen.append((i, v["call"]))
                _add(raw, ok)
                _add(mine["raw"], ok)
                _add(by_call[v["call"]], ok)
                if v["call"] == stamps.PLAN:
                    _add(mine["plan"], ok)
                    if reading["claim"]["op"] == "at_least":
                        said.append(v["x"] / v["n"])
                        happened.append(sx / sn)
                elif v["call"] == stamps.WRONG:
                    _add(mine["wrong"], ok)
        per_line.append({k: ({**v, "share": _pct(v)} if isinstance(v, dict) else v) for k, v in mine.items()})
    out = _finish(by_call, raw, said, happened)
    line_share = [ln["raw"]["held"] / ln["raw"]["lines"] if ln["raw"]["lines"] else 0.0 for ln in per_line]
    for c, t in out["by_call"].items():
        shares = [line_share[i] for i, call in seen if call == c]
        t["same_lines"] = round(sum(shares) / len(shares), 3)
    return {"lines": len(SHEET), "teams": len(teams), "checks": len(seen), **out, "per_line": per_line}


def public_items() -> list[dict]:
    with open(HUNCHES, encoding="utf-8") as f:
        items = [json.loads(ln) for ln in f if ln.strip()]
    return [i for i in items if i.get("source") == "public" and i.get("published")]


def run_public(con, rules: Rules | None = None) -> dict:
    """The published lines, each frozen on the rounds up to its day of publication, then counted on the next series
    that had rounds for it. The hand readings are used, so a parsing slip cannot move this score."""
    rules = rules or load_rules()
    by_call, raw = defaultdict(_blank), _blank()
    said, happened, lines, skipped = [], [], [], {"quoted percentage or map pool": 0, "not in the data": 0,
                                                     "no later series": 0}
    for item in public_items():
        for r in item["hand"]:
            if not r.get("observable", True):
                skipped["not in the data"] += 1
                continue
            if not callable_reading(r):
                skipped["quoted percentage or map pool"] += 1
                continue
            day = (date.fromisoformat(item["published"]) + timedelta(days=1)).isoformat()
            v = engine.check(con, r, rules=rules, before=day)
            _, rows, _ = engine.counted(con, r, rules=rules)
            later = [row for row in rows if row["played_on"] >= day]
            if not later:
                skipped["no later series"] += 1
                continue
            nxt = [row for row in later if row["series_id"] == later[0]["series_id"]]
            sx, sn = sum(int(bool(row["hit"])) for row in nxt), len(nxt)
            ok = held(r["claim"], sx, sn, v["base"], rules)
            if ok is None:
                skipped["quoted percentage or map pool"] += 1
                continue
            call = stamps.call(v["stamp"])
            _add(raw, ok)
            _add(by_call[call], ok)
            if call == stamps.PLAN and r["claim"]["op"] == "at_least":
                said.append(v["x"] / v["n"])
                happened.append(sx / sn)
            lines.append({"id": item["id"], "line": item["text"], "team": r["team"], "published": item["published"],
                          "call": call, "x": v["x"], "n": v["n"], "next_x": sx, "next_n": sn, "held": ok})
    return {"lines": lines, "skipped": skipped, **_finish(by_call, raw, said, happened)}


def headline(part: dict) -> str:
    plan = part["by_call"].get(stamps.PLAN, _blank())
    wrong = part["by_call"].get(stamps.WRONG, _blank())
    raw = part["raw"]

    def pc(t):
        return f"{round(100 * t['held'] / t['lines'])}%" if t["lines"] else "n/a"
    same = f"; the same lines on any team held {round(100 * plan['same_lines'])}%" if "same_lines" in plan else ""
    return (f"{plan['held']} of {plan['lines']} PLAN FOR IT lines held next series ({pc(plan)}{same}); raw hunches "
            f"held {raw['held']} of {raw['lines']} ({pc(raw)}); lines called WRONG held {wrong['held']} of "
            f"{wrong['lines']} ({pc(wrong)})")


def banner(fwd: dict) -> str:
    """One line for the page header, from forward.json."""
    plan = fwd["sheet"]["by_call"][stamps.PLAN]
    return (f"Tested forward: called before each series, {round(100 * plan['held'] / plan['lines'])}% of PLAN FOR IT "
            f"lines ({plan['held']:,} of {plan['lines']:,}) held in the next one, against "
            f"{round(100 * plan['same_lines'])}% for the same lines across all teams.")


def run(con=None) -> dict:
    own = con is None
    con = con or engine.connect()
    try:
        rules = load_rules()
        sheet, public = run_sheet(con, rules), run_public(con, rules)
    finally:
        if own:
            con.close()
    return {"rule": RULE, "sheet_lines": list(SHEET), "headline": headline(sheet), "public_headline": headline(public),
            "sheet": sheet, "public": public}


def main(argv=None) -> int:
    from .proof import _now, _write

    try:
        out = {"made_by": "python -m proveit.forward", "made_at": _now(), **run()}
    except (engine.DataError, ForwardError) as e:
        print(e, file=sys.stderr)
        return 2
    _write("forward.json", out)
    print("sheet: ", out["headline"])
    print("public:", out["public_headline"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
