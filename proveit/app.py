"""The verdict sheet: paste scouting lines, get one stamped card per claim.

    python -m proveit.app --port 8000
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import describe, engine, minimap, second_act, stamps, vocab
from .config import DB_PATH, QUERIES_DIR, RUNS_DIR, TASKS_DIR
from .rules import load_rules

WEB = Path(__file__).with_name("web")
DATA_ERROR = "DATA ERROR"

app = FastAPI(title="Prove It", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=WEB), name="static")


class CheckIn(BaseModel):
    text: str = ""


class CardIn(BaseModel):
    id: str = ""
    line: str = ""
    reading: dict
    sql: str | None = None


class SqlOut(BaseModel):
    id: str
    line: str = ""
    sql: str
    team: str = ""


class TaskIn(BaseModel):
    id: str
    line: str
    what: str = ""
    reason: str = ""
    team: str = ""


# ---------------------------------------------------------------- cards

def claim_id(line: str, k: int = 0) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", line.lower()).strip("-")[:40].strip("-") or "claim"
    return f"{slug}-{hashlib.sha1(line.encode('utf-8')).hexdigest()[:6]}" + (f"-{k + 1}" if k else "")


def card(cid: str, line: str, reading: dict, sql: str | None = None, con=None) -> dict:
    """One card with its coach's call (PLAN FOR IT, WRONG, ...). Never raises: a failure is a DATA ERROR card."""
    out = _card(cid, line, reading, sql, con)
    return {**out, "call": stamps.call(out["stamp"])}


def _card(cid: str, line: str, reading: dict, sql: str | None = None, con=None) -> dict:
    out = {"id": cid, "line": line, "reading": reading}
    rules = load_rules()
    if not reading.get("observable", True):
        out.update(stamp=stamps.CANT, reason=reading.get("reason"), what=reading.get("what"),
                   detector=reading.get("reason") == "in the data, no detector yet")
        return {**out, "prepare": describe.prepare(reading, out, rules),
                "self_prepare": describe.prepare(reading, out, rules, you=True)}
    try:
        out["scope"] = describe.scope(reading, rules)
        out["asserts"] = describe.claim_words(reading["claim"], rules.quantifiers)
        own = con is None
        con = con or engine.connect()
        try:
            v = engine.check(con, reading, sql=sql, rules=rules)
        finally:
            if own:
                con.close()
    except engine.DataError as e:
        return {**out, "stamp": DATA_ERROR, "message": str(e), "sql": sql or _safe_sql(reading)}
    except (KeyError, ValueError, TypeError) as e:
        return {**out, "stamp": DATA_ERROR, "message": f"this reading cannot be checked: {e}",
                "sql": sql or _safe_sql(reading)}
    out = {**out, **v, "headline": describe.headline(reading, v), "edited": bool(sql)}
    return {**out, "prepare": describe.prepare(reading, out, rules),
                "self_prepare": describe.prepare(reading, out, rules, you=True)}


def _safe_sql(reading: dict) -> str:
    try:
        return engine.build_sql(reading)
    except Exception:  # noqa: BLE001 - the card already reports the problem
        return ""


def check_text(text: str) -> dict:
    from .parse import parse_doc

    t0 = time.perf_counter()
    if not text.strip():
        return {"empty": True, "message": "Nothing to check: paste one or more scouting lines.", "cards": [],
                "ms": 0.0}
    teams, players = known_names()
    doc = parse_doc(text, known_teams=teams, known_players=players)
    t_parse = time.perf_counter()
    cards = []
    try:
        con, store_error = engine.connect(), None
    except engine.DataError as e:
        con, store_error = None, str(e)
    try:
        for item in doc:
            for k, r in enumerate(item["readings"]):
                cid = claim_id(item["line"], k)
                # without the store no team name is known, so "no team named" is the store's fault too
                if con is None and (r.get("observable", True) or r.get("reason") == "no team named"):
                    cards.append({"id": cid, "line": item["line"], "reading": r, "stamp": DATA_ERROR, "call": DATA_ERROR,
                                  "message": store_error, "sql": _safe_sql(r) if r.get("observable", True) else ""})
                else:
                    cards.append(card(cid, item["line"], r, con=con))
                if not r.get("observable", True):
                    cards[-1]["team"] = item.get("team")  # the doc's team, for the detector task
    finally:
        if con:
            con.close()
    ms = round((time.perf_counter() - t0) * 1000, 1)
    res = {"cards": cards, "ms": ms, "parse_ms": round((t_parse - t0) * 1000, 1)}
    log_run(text, res)
    return res


def log_run(text: str, res: dict) -> None:
    RUNS_DIR.mkdir(exist_ok=True)
    row = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ms": res["ms"],
           "parse_ms": res["parse_ms"], "lines": len([ln for ln in text.splitlines() if ln.strip()]),
           "stamps": [c["stamp"] for c in res["cards"]]}
    with open(RUNS_DIR / "checks.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


_NAMES: tuple[tuple[str, ...], tuple[str, ...]] | None = None


def known_names() -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(teams, players) in the store, read once the store exists."""
    global _NAMES
    if _NAMES is None:
        try:
            con = engine.connect()
        except engine.DataError:
            return (), ()
        try:
            _NAMES = engine.known_names(con)
        finally:
            con.close()
    return _NAMES


# ---------------------------------------------------------------- JetBrains hand-offs

def find_datagrip() -> str | None:
    found = shutil.which("datagrip64.exe") or shutil.which("datagrip64") or shutil.which("datagrip")
    if found:
        return found
    roots = [os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles", ""),
             os.environ.get("ProgramFiles(x86)", "")]
    pats = ["Programs/DataGrip*/bin/datagrip64.exe", "JetBrains/DataGrip*/bin/datagrip64.exe",
            "JetBrains/Toolbox/apps/datagrip/**/bin/datagrip64.exe", "JetBrains/Toolbox/apps/DataGrip/**/bin/datagrip64.exe"]
    for root in filter(None, roots):
        for p in pats:
            hits = sorted(glob.glob(os.path.join(root, p), recursive=True))
            if hits:
                return hits[-1]
    return None


def query_file(cid: str, line: str, sql: str, team: str) -> Path:
    """queries/<claim-id>.sql: the claim's query, ready to run against local_data/rounds.sqlite."""
    QUERIES_DIR.mkdir(exist_ok=True)
    sql = engine.clean_user_sql(sql)
    t = engine.lit(team)
    # The counted rows' columns depend on the table the claim reads (a map or pool row has no round number).
    table = next((tb for tb in ("team_pool", "team_maps") if re.search(rf"\bFROM\s+{tb}\b", sql, re.I)), "team_rounds")
    counted, what = {"team_pool": ("league, map, games, maps_won, maps_lost, hit", "pool maps"),
                     "team_maps": ("series_id, map, rounds_won, rounds_lost, won, hit", "maps"),
                     "team_rounds": ("series_id, map, round_num, site, buy, won, hit", "rounds")}[table]
    body = (f"-- Prove It: {line}\n-- Data source: local_data/rounds.sqlite (SQLite). Change the team to compare.\n\n"
            f"-- The verdict: x of n\nSELECT sum(hit != 0) AS x, count(*) AS n\nFROM (\n{sql}\n) WHERE team = {t};\n\n"
            f"-- The league base rate\nSELECT league, sum(hit != 0) AS x, count(*) AS n\nFROM (\n{sql}\n)\n"
            f"WHERE league IN (SELECT DISTINCT league FROM {table} WHERE team = {t})\nGROUP BY league;\n\n"
            f"-- The counted {what}\nSELECT {counted}\nFROM (\n{sql}\n) "
            f"WHERE team = {t}\nORDER BY played_on, series_id, game_id;\n")
    path = QUERIES_DIR / f"{cid}.sql"
    path.write_text(body, encoding="utf-8")
    return path


LABEL_ROUNDS = 12


def rounds_to_label(team: str) -> str:
    """The team's latest rounds by reference (series, map, round), with an empty column for a human label."""
    sql = ("SELECT series_id, map, round_num FROM team_rounds WHERE team = {team}\n"
           f"ORDER BY played_on DESC, game_id DESC, round_num LIMIT {LABEL_ROUNDS};")
    head = (f"Watch each round (VOD or 2D replay) and write yes or no. The detector must agree with these labels on "
            f"the local store; the test in `tests/` uses synthetic rounds with the same pattern, never these rows.\n\n")
    if not team:
        return head + "No team was named. Pick the rounds with:\n\n```sql\n" + sql.format(team="'<team>'") + "\n```\n"
    try:
        con = engine.connect()
        try:
            rows = engine.run(con, sql.format(team="?"), (team,))
        finally:
            con.close()
    except engine.DataError as e:
        return head + f"The store could not be read ({e}). Pick the rounds with:\n\n```sql\n" + \
            sql.format(team=engine.lit(team)) + "\n```\n"
    table = "| series | map | round | happened (yes/no) |\n|---|---|---:|---|\n"
    table += "".join(f"| {r['series_id']} | {r['map']} | {r['round_num']} | |\n" for r in rows)
    return head + f"{team}, latest {len(rows)} rounds:\n\n" + table


def task_file(t: TaskIn) -> Path:
    """tasks/<claim-id>.md: the detector a CAN'T OBSERVE claim is waiting for."""
    TASKS_DIR.mkdir(exist_ok=True)
    path = TASKS_DIR / f"{t.id}.md"
    path.write_text(
        f"# Detector task: {t.what or 'unnamed'}\n\n"
        f"Claim: \"{t.line}\"" + (f" (team: {t.team})" if t.team else "") +
        f"\n\nStamp today: CAN'T OBSERVE ({t.reason}).\n\n"
        "## What the detector must produce\n\n"
        f"A per-round column on `team_rounds` that is 1 when \"{t.what}\" happened, so the claim can be counted like "
        "any other (rules.md section 3b).\n\n"
        "## Where the evidence is\n\n"
        "- `kills`: killer and victim positions, time after the barriers drop, side, weapon.\n"
        "- `rounds`: plant position and time, first kill position.\n"
        "- `val-ability-supplements/`: where each ability was cast from and the aim (not where it landed; FIELDS.md).\n\n"
        "## Done when\n\n"
        "1. The rule is written in rules.md before any claim is checked with it.\n"
        "2. A synthetic test in `tests/` covers a round where it happens and one where it does not.\n"
        "3. `fields_check.sql` shows the new column on series 2972913 and a reader agrees with it by hand.\n"
        "4. The parser maps the claim's words to the new measure, and `python -m proveit.eval` still passes.\n\n"
        "## Rounds to label\n\n" + rounds_to_label(t.team),
        encoding="utf-8")
    return path


# ---------------------------------------------------------------- routes

@app.get("/api/health")
def health() -> dict:
    out = {"ok": True, "app": "Prove It", "store": DB_PATH.exists()}
    if out["store"]:
        try:
            con = engine.connect()
            meta = dict(engine.run(con, "SELECT key, value FROM store_meta"))
            con.close()
            from .store.derive import rules_hash
            out.update(team_rounds=int(meta.get("team_rounds", 0)), rules_current=meta.get("rules_sha256") == rules_hash())
        except engine.DataError as e:
            out.update(store_error=str(e))
    return out


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


@app.get("/eval.html")
def eval_page() -> FileResponse:
    return FileResponse(WEB / "eval.html")


@app.get("/api/eval")
def api_eval() -> dict:
    """What `python -m proveit.eval` prints, from the committed parse cache; never rebuilds it."""
    from . import eval as ev

    try:
        return ev.evaluate(rebuild=False)
    except ev.NoCache as e:
        return {"error": str(e)}


@app.get("/api/fields")
def fields() -> dict:
    return vocab.field_list()


@app.get("/api/forward")
def api_forward() -> dict:
    """The forward test's one line, from the last proof run (proof_results/forward.json)."""
    from . import forward
    from .config import PROOF_DIR

    path = PROOF_DIR / "forward.json"
    if not path.exists():
        return {}
    return {"line": forward.banner(json.loads(path.read_text(encoding="utf-8")))}


@app.post("/api/check")
def api_check(body: CheckIn) -> JSONResponse:
    try:
        return JSONResponse(check_text(body.text))
    except Exception as e:  # noqa: BLE001 - never show a stack trace on the sheet
        return JSONResponse({"cards": [], "error": f"{DATA_ERROR}: {type(e).__name__}: {e}", "ms": 0})


@app.post("/api/card")
def api_card(body: CardIn) -> dict:
    return card(body.id or claim_id(body.line), body.line, body.reading, sql=body.sql)


@app.get("/api/second-act")
def api_second_act() -> dict:
    """The frozen LLM report, as it was written, to paste into the sheet. The hosted copy has no such route."""
    rep = second_act.frozen()
    if rep is None:
        return {"available": False}
    return {"available": True, "model": rep["model"], "generated_on": rep["generated_on"], "report": rep["report"],
            "prompt_file": rep["prompt_file"]}


@app.post("/api/minimap")
def api_minimap(body: CardIn) -> dict:
    """Where the card's rounds happened, one schematic per map. The hosted copy has no such route."""
    if not body.reading.get("observable", True):
        return {"why": "Nothing was counted, so there is nothing to draw.", "maps": []}
    try:
        con = engine.connect()
        try:
            return minimap.minimap(con, body.reading, sql=body.sql, rules=load_rules())
        finally:
            con.close()
    except engine.DataError as e:
        return {"why": f"{DATA_ERROR}: {e}", "maps": []}
    except (KeyError, ValueError, TypeError) as e:
        return {"why": f"This reading cannot be drawn: {e}", "maps": []}


@app.post("/api/datagrip")
def api_datagrip(body: SqlOut) -> dict:
    try:
        path = query_file(body.id, body.line, body.sql, body.team)
    except engine.DataError as e:
        return {"ok": False, "message": str(e)}
    exe = find_datagrip()
    if exe:
        subprocess.Popen([exe, str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "path": str(path), "launched": exe}
    return {"ok": True, "path": str(path), "launched": None,
            "message": f"DataGrip not found; the query is at {path}"}


@app.post("/api/task")
def api_task(body: TaskIn) -> dict:
    return {"ok": True, "path": str(task_file(body))}


def main(argv=None) -> int:
    import uvicorn

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args(argv)
    from .parse import parse_doc

    teams, players = known_names()
    parse_doc("", known_teams=teams, known_players=players)  # build the name tables now, not on the first Check
    uvicorn.run(app, host=a.host, port=a.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
