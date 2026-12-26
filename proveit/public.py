"""The live paste box behind the hosted copy: checks pasted notes on this PC, so the GRID data never leaves it.

    python -m proveit.public --port 8766      # binds 127.0.0.1; a tunnel forwards the hosted page's /api/* here

The hosted page (Vercel) rewrites its /api/* to this app through a tunnel, under a secret path prefix kept in
runs/public/prefix.txt (gitignored), so the tunnel address alone answers nothing. What goes out is what a card on
the hosted copy shows (static.trim): stamp, call, counts, interval, league rate, the reading and its SQL text, and a
strip of at most STRIP_MAX counted rounds (map, round number, site, buy, won), and for up to CHARTS_MAX utility or
Operator claims the binned map chart (charts.py: shaded cells, never a position). Nothing else touches the store:
- three routes only: /api/health, /api/check, /api/second-act (the frozen LLM report, already in the repo);
- no SQL can be sent (the reading comes from the parser), and the store opens read-only with a SELECT-only
  authoriser (engine.connect);
- a paste is capped at MAX_CHARS and MAX_LINES; each address gets PER_MINUTE checks a minute and PER_DAY a day,
  and all addresses together DAY_CAP a day, so the strip tiles cannot be scraped into a copy of the data;
- the pasted text is never stored: the run log keeps line counts and stamps only.
The licence lets results, statistics and charts derived from the data be shown in hackathon demos and to judges
(4b); it forbids re-hosting the data or a derivative that rebuilds it (3a), which is why the rows stay here.
"""
from __future__ import annotations

import argparse
import secrets
import sys
import threading
import time
from collections import defaultdict, deque

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import app as local
from . import second_act
from .config import RUNS_DIR
from .static import trim, with_charts

PREFIX_FILE = RUNS_DIR / "public" / "prefix.txt"
MAX_CHARS = 4000
MAX_LINES = 40
STRIP_MAX = 40
CHARTS_MAX = 4  # map charts per check (charts.py), the slowest part of a card
PER_MINUTE = 10
PER_DAY = 120
DAY_CAP = 600
OFFLINE = "The live checker could not check that just now."


class CheckIn(BaseModel):
    text: str = ""


class Limiter:
    """Sliding-window counts per address, plus one daily cap for everyone."""

    def __init__(self, per_minute=PER_MINUTE, per_day=PER_DAY, day_cap=DAY_CAP, clock=time.monotonic):
        self.per_minute, self.per_day, self.day_cap, self.clock = per_minute, per_day, day_cap, clock
        self.hits: dict[str, deque] = defaultdict(deque)
        self.all: deque = deque()
        self.lock = threading.Lock()

    def allow(self, who: str) -> str | None:
        """None when the check may run (and counts it), else why not."""
        now = self.clock()
        with self.lock:
            q = self.hits[who]
            while q and now - q[0] > 86400:
                q.popleft()
            while self.all and now - self.all[0] > 86400:
                self.all.popleft()
            if len(self.all) >= self.day_cap:
                return "The live checker has done its checks for today; the example below is the frozen proof run."
            if len(q) >= self.per_day:
                return "That is today's limit of checks from one address; run Prove It locally for more."
            if sum(1 for t in q if now - t <= 60) >= self.per_minute:
                return "Too many checks in a minute; wait a moment and press Check my plan again."
            q.append(now)
            self.all.append(now)
            return None


def client_of(request: Request) -> str:
    """The caller's address: the first X-Forwarded-For hop (the proxy chain sets it), else the socket's."""
    fwd = request.headers.get("x-forwarded-for", "")
    first = fwd.split(",")[0].strip()
    return first or (request.client.host if request.client else "unknown")


def public_card(card: dict) -> dict:
    """A card as the hosted copy shows it, the strip cut to the latest STRIP_MAX counted rounds."""
    out = trim(card)
    rounds = out.get("rounds") or []
    if len(rounds) > STRIP_MAX:
        out["rounds"] = rounds[-STRIP_MAX:]
        out["rounds_cut"] = len(rounds)
    return out


def check(text: str) -> dict:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(text) > MAX_CHARS or len(lines) > MAX_LINES:
        return {"cards": [], "error": f"That paste is too long for the hosted copy: keep it under {MAX_LINES} lines "
                                      f"and {MAX_CHARS} characters, or run Prove It locally.", "ms": 0}
    res = local.check_text(text)
    if res.get("empty"):
        return res
    cards = with_charts([public_card(c) for c in res["cards"]], most=CHARTS_MAX)
    return {"cards": cards, "ms": res["ms"], "live": True}


def make_app(prefix: str = "", limiter: Limiter | None = None) -> FastAPI:
    """The public app; every route sits under /<prefix> when one is given."""
    limiter = limiter or Limiter()
    base = f"/{prefix.strip('/')}" if prefix.strip("/") else ""
    api = FastAPI(title="Prove It live", docs_url=None, redoc_url=None, openapi_url=None)

    @api.get(f"{base}/api/health")
    def health() -> dict:
        return {"ok": True, "live": True, "store": local.DB_PATH.exists()}

    @api.post(f"{base}/api/check")
    def api_check(body: CheckIn, request: Request) -> JSONResponse:
        why = limiter.allow(client_of(request))
        if why:
            return JSONResponse({"cards": [], "error": why, "limited": True, "ms": 0}, status_code=429)
        try:
            return JSONResponse(check(body.text))
        except Exception:  # noqa: BLE001 - never a stack trace or a path on the public page
            return JSONResponse({"cards": [], "error": OFFLINE, "ms": 0}, status_code=500)

    @api.get(f"{base}/api/second-act")
    def api_second_act() -> dict:
        rep = second_act.frozen()
        if rep is None:
            return {"available": False}
        return {"available": True, "model": rep["model"], "generated_on": rep["generated_on"],
                "report": rep["report"], "prompt_file": rep["prompt_file"]}

    return api


def prefix(make: bool = True) -> str:
    """The secret path prefix, made once and kept in runs/public/prefix.txt."""
    if PREFIX_FILE.exists():
        return PREFIX_FILE.read_text(encoding="utf-8").strip()
    if not make:
        raise FileNotFoundError(PREFIX_FILE)
    PREFIX_FILE.parent.mkdir(parents=True, exist_ok=True)
    p = secrets.token_urlsafe(18)
    PREFIX_FILE.write_text(p + "\n", encoding="utf-8")
    return p


def main(argv=None) -> int:
    import uvicorn

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8766)
    a = ap.parse_args(argv)
    if sys.stdout is None or sys.stderr is None:  # started windowless (pythonw, at logon): log to a file instead
        PREFIX_FILE.parent.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(PREFIX_FILE.with_name("live.log"), "a", encoding="utf-8", buffering=1)
    from .parse import parse_doc

    teams, players = local.known_names()
    parse_doc("", known_teams=teams, known_players=players)  # build the name tables now, not on the first Check
    uvicorn.run(make_app(prefix()), host="127.0.0.1", port=a.port, log_level="warning", proxy_headers=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
