"""Build the hosted read-only copy: the example docs' cards and their round strips, nothing else.

    python -m proveit.static             # needs local_data/rounds.sqlite and a current proof_results/
    python -m proveit.static --out DIR   # default site/ (gitignored); upload that folder as a static site

It sends the example doc (and the self-scout doc, a rival's notes on Cloud9) through the app's own /api/check on the local store and keeps only what the cards show:
aggregates (stamp, x of n, interval, league rate, the reading and its SQL) and, per counted round, the strip tile
(map, round number, site, buy, won, whether the claim held). No series ids, opponents, dates, round tables or store
go in, and the page cannot run a query. Every card must equal proof_results/demo.json (the self-scout's,
proof_results/self_scout.json: same stamp, counts and counted rounds), so the hosted numbers are the proof run's; run `python -m proveit.proof` first. The eval page
(eval.html) shows proof_results/eval.json as it is.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from . import charts, engine, forward
from .config import PROOF_DIR, ROOT
from .proof import DEMO_DOC, SELF_DOC

SITE_DIR = ROOT / "site"
WEB = Path(__file__).with_name("web")
CARD_KEYS = ("id", "line", "call", "stamp", "core_stamp", "headline", "scope", "asserts", "target", "x", "n", "rate",
             "lo", "hi", "base", "base_x", "base_n", "why", "reason", "what", "message", "prepare", "self_prepare",
             "unit", "team", "sql", "reading", "chart")
ROUND_KEYS = ("map", "round_num", "site", "buy", "won", "hit", "league", "maps_won", "maps_lost")
RECENT_KEYS = ("since", "x", "n", "stamp")


def trim(card: dict) -> dict:
    """A card as the hosted page may show it."""
    out = {k: card[k] for k in CARD_KEYS if k in card}
    if card.get("recent"):
        out["recent"] = {k: card["recent"].get(k) for k in RECENT_KEYS}
    if "rounds" in card:
        out["rounds"] = [{k: r[k] for k in ROUND_KEYS if k in r} for r in card["rounds"]]
    return out


def payload(doc: str = DEMO_DOC, self_doc: str | None = SELF_DOC) -> dict:
    """The page's data: the example doc's cards, and under "self" the self-scout doc's cards (none when None)."""
    from fastapi.testclient import TestClient

    from . import app as appmod

    client = TestClient(appmod.app)

    def cards_of(text: str) -> list[dict]:
        res = client.post("/api/check", json={"text": text}).json()
        if res.get("error"):
            raise RuntimeError(res["error"])
        return with_charts([trim(c) for c in res.get("cards", [])])

    out = {"doc": doc, "cards": cards_of(doc), "fields": client.get("/api/fields").json()}
    if self_doc:
        out["self"] = {"doc": self_doc, "cards": cards_of(self_doc)}
    return out


def with_charts(cards: list[dict], most: int | None = None) -> list[dict]:
    """Add the binned map chart (charts.py) to the utility and Operator cards, at most `most` of them."""
    todo = [c for c in cards if charts.wanted(c)][:most]
    if todo:
        con = engine.connect()
        try:
            for c in todo:
                chart = charts.for_card(c, con)
                if chart:
                    c["chart"] = chart
        finally:
            con.close()
    return cards


def differences(cards: list[dict], proof: dict) -> list[str]:
    """Where the cards differ from a proof run file (demo.json, self_scout.json); empty when they are its numbers."""
    want = proof.get("cards", [])
    if len(cards) != len(want):
        return [f"{len(cards)} cards, the proof run has {len(want)}"]
    out = []
    for c, w in zip(cards, want):
        for k in ("line", "stamp", "x", "n", "base_x", "base_n"):
            if c.get(k) != w.get(k):
                out.append(f"{w.get('id')}: {k} {c.get(k)!r} here, {w.get(k)!r} in the proof run")
        got = [(r.get("map"), r.get("round_num"), bool(r.get("hit"))) for r in c.get("rounds", [])]
        ref = [(r.get("map"), r.get("round"), r.get("hit")) for r in w.get("counted", [])]
        if got != ref:
            out.append(f"{w.get('id')}: the counted rounds differ from the proof run")
        if charts.counts(c.get("chart")) != w.get("chart"):
            out.append(f"{w.get('id')}: the map chart {charts.counts(c.get('chart'))} here, "
                       f"{w.get('chart')} in the proof run")
    return out


def timer(timings: dict, proof: dict) -> str:
    first = timings["first_check"]
    return (f"Checked {timings['cards']} claims in {first['round_trip_ms']} ms (server {first['server_ms']} ms) on the "
            f"full store · proof run {proof['made_at']}")


def _page(out: Path, name: str, script: str, data_js: str, var: str, data: dict) -> None:
    """Copy web/<name> to out/, loading static/<data_js> (which sets window.<var>) before static/<script>."""
    tag = f'<script src="static/{script}"></script>'
    page = (WEB / name).read_text(encoding="utf-8")
    if tag not in page:
        raise ValueError(f"web/{name} does not load static/{script}")
    (out / name).write_text(page.replace(tag, f'<script src="static/{data_js}"></script>\n{tag}'), encoding="utf-8")
    js = f"window.{var} = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n"
    (out / "static" / data_js).write_text(js, encoding="utf-8")


def build(out: Path, data: dict, eval_res: dict) -> Path:
    """Write the sheet (index.html + data.js) and the eval page (eval.html + eval-data.js) into out/."""
    (out / "static").mkdir(parents=True, exist_ok=True)
    for name in ("app.css", "app.js", "eval.js"):
        shutil.copyfile(WEB / name, out / "static" / name)
    _page(out, "index.html", "app.js", "data.js", "PROVEIT_STATIC", data)
    _page(out, "eval.html", "eval.js", "eval-data.js", "PROVEIT_EVAL", eval_res)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=SITE_DIR)
    a = ap.parse_args(argv)
    proof = json.loads((PROOF_DIR / "demo.json").read_text(encoding="utf-8"))
    timings = json.loads((PROOF_DIR / "timings.json").read_text(encoding="utf-8"))
    me = PROOF_DIR / "self_scout.json"
    if not me.exists():
        print("not built: proof_results/self_scout.json is missing; run python -m proveit.proof first")
        return 1
    self_proof = json.loads(me.read_text(encoding="utf-8"))
    data = payload()
    diff = differences(data["cards"], proof) + [f"self-scout {d}" for d in differences(data["self"]["cards"],
                                                                                      self_proof)]
    if diff:
        print("not built: the store no longer gives the proof run's cards; run python -m proveit.proof first")
        print("\n".join(f"  {d}" for d in diff))
        return 1
    data["timer"] = timer(timings, proof)
    data["self"]["timer"] = f"{len(data['self']['cards'])} claims · frozen proof run {self_proof['made_at']}"
    fwd = PROOF_DIR / "forward.json"
    if fwd.exists():
        data["forward"] = forward.banner(json.loads(fwd.read_text(encoding="utf-8")))
    eval_res = json.loads((PROOF_DIR / "eval.json").read_text(encoding="utf-8"))
    build(a.out, data, eval_res)
    print(f"wrote {a.out} ({len(data['cards'])} cards + {len(data['self']['cards'])} self-scout cards, "
          f"{sum(len(c.get('rounds', [])) for c in data['cards'])} strip tiles; eval page from proof_results/eval.json"
          f" of {eval_res['run_at']}); proof run {proof['made_at']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
