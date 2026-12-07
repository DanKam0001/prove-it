"""Score the parser and the verdicts against the hand labels.

    python -m proveit.eval          # uses eval/parse_cache.json when parser, rules and lines are unchanged
    python -m proveit.eval --cold   # re-parse every line, re-check every reading on the store, rewrite the cache

The cache holds the parses and the card counts (stamp, x, n), never a round, so the scores can be rebuilt without
the data folder (CI). A cold run needs local_data/rounds.sqlite: the parser reads team and player names from it.

Two scores, each split public / constructed:
- parse: a line is right when its readings equal the hand readings in eval/hunches.jsonl;
- stamp: the stamp the product gives each hand reading's line against eval/labels.json (counted from the raw feeds
  by eval/label_by_count.py), with an always-SUPPORTED baseline beside it.
The grammar was written with these lines in view, so this is a development set, not a held-out test.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import engine, stamps
from .config import DB_PATH, PROOF_DIR, ROOT, RULES_PATH
from .rules import load_rules

HUNCHES = ROOT / "eval" / "hunches.jsonl"
LABELS = ROOT / "eval" / "labels.json"
CACHE = ROOT / "eval" / "parse_cache.json"
NO_READING = "NO READING"
DATA_ERROR = "DATA ERROR"
SOURCES = ("public", "constructed")
DEV_SET = ("The grammar was written with these lines in view: this is a development set, not a held-out test. "
           "Public and constructed lines are scored separately.")


def _text(p: Path) -> bytes:
    return p.read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8")


def inputs_sha256() -> dict[str, str]:
    """What a cached run depends on. Line endings are normalised so a Windows and a Linux checkout agree."""
    code = sorted((ROOT / "proveit" / "parse").glob("*.py")) + [ROOT / "proveit" / f for f in
                                                              ("engine.py", "stamps.py", "rules.py")]
    h = hashlib.sha256()
    for p in code:
        h.update(p.relative_to(ROOT).as_posix().encode() + b"\0" + _text(p))
    return {"code": h.hexdigest(), "rules": hashlib.sha256(_text(RULES_PATH)).hexdigest(),
            "hunches": hashlib.sha256(_text(HUNCHES)).hexdigest()}


def load_items() -> list[dict]:
    with open(HUNCHES, encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def norm(r: dict) -> dict:
    """A reading with defaults dropped, so hand and parsed readings compare on what they say."""
    if not r.get("observable", True):
        return {"cant": r.get("reason")}
    d = {k: v for k, v in r.items() if v not in (None, False) and k != "observable"}
    if d.get("unit") == "round":
        d.pop("unit")
    if "value" in d.get("claim", {}):
        d["claim"] = {**d["claim"], "value": round(d["claim"]["value"], 3)}
    return d


# ---------------------------------------------------------------- cold run

def _card(con, reading: dict, rules) -> dict:
    if not reading.get("observable", True):
        return {"stamp": stamps.CANT}
    try:
        v = engine.check(con, reading, rules=rules)
    except (engine.DataError, KeyError, ValueError, TypeError) as e:
        return {"stamp": DATA_ERROR, "message": str(e)}
    return {"stamp": v["stamp"], "x": v["x"], "n": v["n"]}


def cold() -> dict:
    from .parse import parse_line

    con = engine.connect()
    rules = load_rules()
    teams, players = engine.known_names(con)
    items = load_items()
    t0 = time.perf_counter()
    parses = {}
    for it in items:
        ctx = it.get("context") or {}
        parses[it["id"]] = parse_line(it["text"], teams=ctx.get("teams"), map=ctx.get("map"), known_teams=teams,
                                      known_players=players)
    t_parse = time.perf_counter() - t0
    t1 = time.perf_counter()
    out = {}
    for it in items:
        out[it["id"]] = {"readings": parses[it["id"]],
                         "cards": [_card(con, r, rules) for r in parses[it["id"]]],
                         "hand_cards": [_card(con, r, rules) for r in it.get("hand") or []]}
    t_check = time.perf_counter() - t1
    con.close()
    n_read = sum(len(v["readings"]) for v in out.values())
    return {"made_by": "python -m proveit.eval --cold",
            "made_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "sha256": inputs_sha256(),
            "cold_run": {"lines": len(items), "readings_parsed": n_read, "parse_s": round(t_parse, 3),
                         "check_s": round(t_check, 3), "total_s": round(t_parse + t_check, 3)},
            "items": out}


# ---------------------------------------------------------------- scores

def _pred_stamps(hand: list[dict], got: list[dict], cards: list[dict]) -> list[str]:
    """The stamp the product gave each hand reading: the card of the equal parsed reading, else the card in the
    same position, else NO READING."""
    want_n = [norm(r) for r in hand]
    got_n = [norm(r) for r in got]
    out = []
    for i, w in enumerate(want_n):
        j = got_n.index(w) if w in got_n else (i if i < len(got_n) else None)
        out.append(cards[j]["stamp"] if j is not None else NO_READING)
    return out


def score(cache: dict, items: list[dict], labels: dict) -> dict:
    parse = {s: Counter() for s in SOURCES}
    stamp = {s: {"matrix": {}, "labels": 0, "agree": 0, "baseline": 0} for s in SOURCES}
    misses, stamp_misses, hand_check = [], [], {"readings": 0, "identical": 0, "differ": []}
    for it in items:
        src, iid = it["source"], it["id"]
        c = cache["items"][iid]
        hand, got = it.get("hand") or [], c["readings"]
        want_n, got_n = [norm(r) for r in hand], [norm(r) for r in got]
        p = parse[src]
        p["lines"] += 1
        p["lines_right"] += want_n == got_n
        p["hand_readings"] += len(want_n)
        p["parsed_readings"] += len(got_n)
        left = list(got_n)
        for w in want_n:
            if w in left:
                left.remove(w)
                p["readings_matched"] += 1
        if want_n != got_n:
            misses.append({"id": iid, "source": src, "text": it["text"], "want": want_n, "got": got_n})
        lab = labels.get(iid, [])
        for k, (pred, want) in enumerate(zip(_pred_stamps(hand, got, c["cards"]), lab)):
            s = stamp[src]
            s["labels"] += 1
            s["agree"] += pred == want["stamp"]
            if pred != want["stamp"]:
                stamp_misses.append({"id": iid, "source": src, "reading": k, "label": want["stamp"], "got": pred})
            s["baseline"] += want["stamp"] == stamps.SUPPORTED
            row = s["matrix"].setdefault(want["stamp"], {})
            row[pred] = row.get(pred, 0) + 1
        for k, (mine, want) in enumerate(zip(c.get("hand_cards", []), lab)):
            hand_check["readings"] += 1
            same = mine["stamp"] == want["stamp"] and mine.get("x") == want.get("x") and mine.get("n") == want.get("n")
            hand_check["identical"] += same
            if not same:
                hand_check["differ"].append({"id": iid, "reading": k, "store": mine,
                                             "raw_feeds": {key: want.get(key) for key in ("stamp", "x", "n")}})
    parse_out = {s: dict(parse[s]) for s in SOURCES}
    parse_out["all"] = dict(sum((parse[s] for s in SOURCES), Counter()))
    stamp["all"] = {"labels": sum(stamp[s]["labels"] for s in SOURCES),
                    "agree": sum(stamp[s]["agree"] for s in SOURCES),
                    "baseline": sum(stamp[s]["baseline"] for s in SOURCES), "matrix": {}}
    for s in SOURCES:
        for lab_stamp, row in stamp[s]["matrix"].items():
            tgt = stamp["all"]["matrix"].setdefault(lab_stamp, {})
            for pred, n in row.items():
                tgt[pred] = tgt.get(pred, 0) + n
    return {"parse": parse_out, "stamp": stamp, "engine_vs_labels": hand_check, "misses": misses,
            "stamp_misses": stamp_misses}


def first_commit(path: str) -> str | None:
    """Date of the commit that first added `path` (a file or folder), from git; None outside a checkout."""
    try:
        out = subprocess.run(["git", "log", "--diff-filter=A", "--format=%cI", "--", path], cwd=ROOT,
                             capture_output=True, text=True, timeout=20).stdout.split()
    except (OSError, subprocess.SubprocessError):
        return None
    return out[-1] if out else None


# ---------------------------------------------------------------- report

def _pct(a: int, b: int) -> str:
    return f"{a}/{b}" + (f" ({100 * a / b:.1f}%)" if b else "")


def report(res: dict) -> str:
    out = []
    for s in (*SOURCES, "all"):
        p, st = res["parse"][s], res["stamp"][s]
        out.append(f"{s:12} parse: lines {_pct(p.get('lines_right', 0), p.get('lines', 0))}, readings "
                   f"{p.get('readings_matched', 0)} of {p.get('hand_readings', 0)} hand / "
                   f"{p.get('parsed_readings', 0)} parsed")
        out.append(f"{'':12} stamp: {_pct(st['agree'], st['labels'])} vs always-SUPPORTED "
                   f"{_pct(st['baseline'], st['labels'])}")
    hc = res["engine_vs_labels"]
    out.append(f"store vs raw-feed labels on the hand readings: {hc['identical']}/{hc['readings']} identical")
    for d in hc["differ"]:
        out.append(f"    {d['id']}#{d['reading']}: store {d['store']} raw feeds {d['raw_feeds']}")
    out.append(f"misses ({len(res['misses'])}): " + " ".join(m["id"] for m in res["misses"]))
    out.append(f"stamp misses ({len(res['stamp_misses'])}): " + " ".join(
        f"{m['id']}#{m['reading']} {m['label']} -> {m['got']}" for m in res["stamp_misses"]))
    cr = res["cold_run"]
    out.append(f"cold run: {cr['lines']} lines, parse {cr['parse_s']}s + check {cr['check_s']}s "
               f"= {cr['total_s']}s ({res['cache']['made_at']}); this run {res['this_run_s']}s"
               + (" from the cache" if res["cache"]["used"] else ""))
    out.append(DEV_SET)
    return "\n".join(out)


GATED = (("parse", "lines_right"), ("parse", "readings_matched"), ("stamp", "agree"))


def worse_than(res: dict, ref: dict) -> list[str]:
    """Scores below the reference run's, per source. CI fails on any."""
    out = []
    for s in (*SOURCES, "all"):
        for part, key in GATED:
            now, before = res[part][s].get(key, 0), ref.get(part, {}).get(s, {}).get(key, 0)
            if now < before:
                out.append(f"{s} {part} {key}: {now} < {before}")
    return out


class NoCache(RuntimeError):
    """The parse cache is missing or stale and there is no store to rebuild it from."""


def evaluate(cold_run: bool = False, rebuild: bool = True) -> dict:
    """The scores `python -m proveit.eval` prints and writes. The eval page (/api/eval) shows this same dict; it
    passes rebuild=False so a page view never rewrites the cache."""
    t0 = time.perf_counter()
    sha = inputs_sha256()
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else None
    fresh = cache is not None and cache.get("sha256") == sha
    if cold_run or not fresh:
        if not rebuild:
            raise NoCache("eval/parse_cache.json is " + ("missing" if cache is None else "out of date") +
                          ": run `python -m proveit.eval` once, then reload this page.")
        if not DB_PATH.exists():
            why = "missing" if cache is None else "out of date (parser, rules or lines changed)"
            raise NoCache(f"eval/parse_cache.json is {why} and there is no round store to rebuild it from.\n"
                          "Run `python -m proveit.eval --cold` where local_data/rounds.sqlite exists, then commit "
                          "the cache.")
        cache = cold()
        CACHE.write_text(json.dumps(cache, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        used = False
    else:
        used = True
    labels = json.loads(LABELS.read_text(encoding="utf-8"))
    items = load_items()
    res = score(cache, items, labels["labels"])
    return {"made_by": "python -m proveit.eval" + (" --cold" if not used else ""),
            "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "note": DEV_SET,
            "cache": {"used": used, "made_at": cache["made_at"], "sha256": cache["sha256"]},
            "cold_run": cache["cold_run"],
            "this_run_s": round(time.perf_counter() - t0, 3),
            "labels": {"made_by": labels["made_by"], "stamps": labels["stamps"]},
            "committed": {"eval/hunches.jsonl": first_commit("eval/hunches.jsonl"),
                          "eval/labels.json": first_commit("eval/labels.json"),
                          "proveit/parse/": first_commit("proveit/parse")},
            **res}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cold", action="store_true", help="re-parse and re-check everything, rewrite the cache")
    ap.add_argument("--out", type=Path, default=PROOF_DIR / "eval.json")
    ap.add_argument("--no-worse-than", type=Path, metavar="EVAL_JSON",
                    help="exit 1 if a parse or stamp score is below the one in this file (CI: proof_results/eval.json)")
    a = ap.parse_args(argv)
    ref = json.loads(a.no_worse_than.read_text(encoding="utf-8")) if a.no_worse_than else None
    try:
        res = evaluate(a.cold)
    except NoCache as e:
        print(e, file=sys.stderr)
        return 2
    print(report(res))
    a.out.parent.mkdir(exist_ok=True)
    a.out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {a.out.relative_to(ROOT) if a.out.is_relative_to(ROOT) else a.out}")
    if ref is not None:
        drops = worse_than(res, ref)
        for d in drops:
            print(f"WORSE than {a.no_worse_than}: {d}", file=sys.stderr)
        if drops:
            return 1
        print(f"no score below {a.no_worse_than}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
