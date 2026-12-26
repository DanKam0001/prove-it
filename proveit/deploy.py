"""Put the hosted read-only copy online, after checking that only the cards and their strip tiles go up.

    python -m proveit.deploy              # check site/ and stage it; uploads nothing
    python -m proveit.deploy --preview    # upload to a Vercel preview (behind Vercel login on a new project)
    python -m proveit.deploy --prod       # the public copy; only with the submission
    python -m proveit.deploy --prod --live https://HOST:PORT   # and send the paste box to the live checker

Build site/ first with `python -m proveit.static`. The check refuses to upload unless:
- site/ holds exactly the seven files the builder writes;
- the sheet's cards equal proof_results/demo.json (the self-scout's, self_scout.json) and carry only the keys the
  builder keeps;
- no file holds a series, game or round id, a date, a position, a local path, an email address or anything shaped
  like a key or token.
It then copies site/ to runs/deploy/prove-it/ (gitignored) with a vercel.json that asks search engines not to index
the page, and runs the Vercel CLI from there, so the Vercel project is called prove-it.

With --live, the staged vercel.json also rewrites /api/* to the live checker (python -m proveit.public) at that
tunnel address under its secret prefix (runs/public/prefix.txt). The address and prefix go only into the staged
vercel.json, which is uploaded to Vercel but never committed; the browser sees the vercel.app address only.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .config import PROOF_DIR, RUNS_DIR
from .static import CARD_KEYS, RECENT_KEYS, ROUND_KEYS, SITE_DIR, differences

STAGE = RUNS_DIR / "deploy" / "prove-it"
FILES = sorted(["index.html", "eval.html", "static/app.css", "static/app.js", "static/eval.js", "static/data.js",
                "static/eval-data.js"])
MAX_BYTES = 512 * 1024
VERCEL_JSON = {"headers": [{"source": "/(.*)", "headers": [{"key": "X-Robots-Tag", "value": "noindex, nofollow"}]}]}

# Words that only appear when something beyond the cards got in: ids, dates, positions, the store itself.
FORBIDDEN_WORDS = ("series_id", "game_id", "round_id", "played_on", "played_at", "plant_x", "plant_y", "fk_x",
                   "fk_y", '"points"', '"positions"', '"spawns"', '"path"', "minimap", "rounds.sqlite", "local_data",
                   "stl-hackathon", ".zst")
LEAKS = {
    "a 7+ digit id": re.compile(r"(?<![\w.])\d{7,}(?![\w.])"),
    "a date": re.compile(r"\b20\d\d-\d\d-\d\d"),
    "a local path": re.compile(r"[A-Za-z]:[\\/]{1,2}(?:Users|Windows)|/home/\w|/Users/\w", re.I),
    "an email address": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "a key or token": re.compile(r"sk-[A-Za-z0-9_-]{16,}|ghp_\w{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}|"
                                 r"xox[bp]-[\w-]{10,}|(?:api[_-]?key|secret|password|token)\s*[:=]\s*['\"][^'\"]{8,}",
                                 re.I),
}
DATA_FILES = ("static/data.js", "static/eval-data.js")


def _load_js(path: Path, var: str) -> dict:
    text = path.read_text(encoding="utf-8").strip()
    head = f"window.{var} = "
    if not text.startswith(head) or not text.endswith(";"):
        raise ValueError(f"{path.name} does not set window.{var}")
    return json.loads(text[len(head):-1])


def _sheet_text(data: dict, sql: bool = True) -> str:
    """The sheet's data as text, minus the dates it shows on purpose: the timer lines (when the proof run was made)
    and each card's recent-form window start (the store's last day minus the rule's days, not a match date). With
    sql=False the cards' SQL text goes too: a query names columns such as game_id to join on, which is not data."""
    def cards(cs: list[dict]) -> list[dict]:
        cs = [{**c, "recent": {k: v for k, v in c["recent"].items() if k != "since"}} if c.get("recent") else c
              for c in cs]
        return cs if sql else [{k: v for k, v in c.items() if k != "sql"} for c in cs]

    data = {k: v for k, v in data.items() if k != "timer"}
    data["cards"] = cards(data.get("cards", []))
    if isinstance(data.get("self"), dict):
        data["self"] = {k: v for k, v in data["self"].items() if k != "timer"}
        data["self"]["cards"] = cards(data["self"].get("cards", []))
    return json.dumps(data, ensure_ascii=False)


def check_site(site: Path, proof: dict | None = None, self_proof: dict | None = None) -> list[str]:
    """Problems that stop an upload; empty when site/ is the cards, their strip tiles and the eval page only."""
    if not site.is_dir():
        return [f"{site} does not exist; run python -m proveit.static first"]
    problems = []
    files = sorted(p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file())
    if files != FILES:
        extra, missing = sorted(set(files) - set(FILES)), sorted(set(FILES) - set(files))
        problems.append(f"files differ from the builder's: extra {extra}, missing {missing}")
    size = sum((site / f).stat().st_size for f in files)
    if size > MAX_BYTES:
        problems.append(f"{size} bytes, more than the {MAX_BYTES} a page of a few cards needs")

    try:
        data = _load_js(site / "static" / "data.js", "PROVEIT_STATIC")
        cards = data.get("cards", [])
        mine = (data.get("self") or {}).get("cards", [])
        if set(data.get("self") or {}) - {"doc", "cards", "timer"}:
            problems.append(f"self carries {sorted(set(data['self']) - {'doc', 'cards', 'timer'})}")
        for c in cards + mine:
            extra = set(c) - set(CARD_KEYS) - {"recent", "rounds"}
            if extra:
                problems.append(f"{c.get('id')}: keys the builder does not keep: {sorted(extra)}")
            for r in c.get("rounds", []):
                if set(r) - set(ROUND_KEYS):
                    problems.append(f"{c.get('id')}: a strip tile carries {sorted(set(r) - set(ROUND_KEYS))}")
                    break
            if set(c.get("recent") or {}) - set(RECENT_KEYS):
                problems.append(f"{c.get('id')}: recent carries {sorted(set(c['recent']) - set(RECENT_KEYS))}")
        if proof is not None:
            problems += differences(cards, proof)
        if self_proof is not None:
            problems += [f"self-scout {d}" for d in differences(mine, self_proof)]
    except (OSError, ValueError) as e:
        problems.append(f"static/data.js: {e}")
        data = {}

    for f in files:
        if f not in FILES:
            continue
        path = site / f
        text = path.read_text(encoding="utf-8", errors="replace")
        leaks = dict(LEAKS)
        words = text
        if f == "static/data.js" and data:
            text, words = _sheet_text(data), _sheet_text(data, sql=False)
        elif f == "static/eval-data.js":
            leaks.pop("a date")  # the eval page shows when the labels and the parser were committed: our dates
        if f in DATA_FILES:  # the page code names fields the local app uses; only the data must not carry them
            problems += [f"{f}: contains {w}" for w in FORBIDDEN_WORDS if w in words]
        for what, pattern in leaks.items():
            m = pattern.search(text)
            if m:
                problems.append(f"{f}: contains {what} ({m.group(0)[:40]!r})")
    return problems


def vercel_json(live: str | None = None, prefix: str = "") -> dict:
    """The staged vercel.json: noindex everywhere, and with a live checker, /api/* proxied to it."""
    out = json.loads(json.dumps(VERCEL_JSON))
    if live:
        base = live.rstrip("/") + (f"/{prefix.strip('/')}" if prefix.strip("/") else "")
        out["rewrites"] = [{"source": "/api/:path*", "destination": f"{base}/api/:path*"}]
        out["headers"].append({"source": "/api/(.*)", "headers": [{"key": "Cache-Control", "value": "no-store"}]})
    return out


def live_health(live: str, prefix: str) -> str | None:
    """None when the live checker answers through the tunnel, else what went wrong."""
    import urllib.request

    url = live.rstrip("/") + f"/{prefix.strip('/')}/api/health"
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            h = json.loads(r.read().decode("utf-8"))
    except Exception as e:  # noqa: BLE001 - reported, the upload stops
        return f"the live checker did not answer: {type(e).__name__}"
    return None if h.get("live") and h.get("store") else f"the live checker answered without its store: {h}"


def stage(site: Path, dest: Path = STAGE, live: str | None = None, prefix: str = "") -> Path:
    """Copy the checked site to dest with its vercel.json; keep dest/.vercel (the project link) between runs."""
    dest.mkdir(parents=True, exist_ok=True)
    for p in dest.iterdir():
        if p.name == ".vercel":
            continue
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    for f in FILES:
        (dest / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(site / f, dest / f)
    (dest / "vercel.json").write_text(json.dumps(vercel_json(live, prefix), indent=1) + "\n", encoding="utf-8")
    return dest


def _urls(text: str) -> list[str]:
    """Vercel URLs in CLI output, in order, once each (the CLI prints them with or without https://)."""
    seen = []
    for host in re.findall(r"(?:https://)?([\w-]+(?:\.[\w-]+)*\.vercel\.app)", text):
        if host not in seen:
            seen.append(host)
    return [f"https://{h}" for h in seen]


def vercel(dest: Path, prod: bool) -> list[str]:
    """Upload dest; return the deployment URL first, then its aliases (the stable public one for --prod)."""
    exe = shutil.which("vercel") or shutil.which("vercel.cmd")
    if not exe:
        raise RuntimeError("the Vercel CLI is not installed (npm i -g vercel) or not on PATH")
    cmd = [exe, "deploy", "--yes"] + (["--prod"] if prod else [])
    run = {"cwd": dest, "capture_output": True, "text": True, "encoding": "utf-8", "errors": "replace"}
    res = subprocess.run(cmd, timeout=600, **run)
    if res.returncode != 0:
        raise RuntimeError(f"vercel deploy failed ({res.returncode}): {res.stderr.strip()[-800:]}")
    urls = _urls(res.stdout + res.stderr)
    if not urls:
        return [res.stdout.strip()]
    info = subprocess.run([exe, "inspect", urls[0]], timeout=120, **run)
    return urls[:1] + [u for u in _urls(info.stdout + info.stderr) if u != urls[0]]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", type=Path, default=SITE_DIR)
    where = ap.add_mutually_exclusive_group()
    where.add_argument("--preview", action="store_true", help="upload to a Vercel preview")
    where.add_argument("--prod", action="store_true", help="upload the public copy (with the submission only)")
    ap.add_argument("--live", metavar="URL", help="the live checker's tunnel address (python -m proveit.public)")
    a = ap.parse_args(argv)
    proof = json.loads((PROOF_DIR / "demo.json").read_text(encoding="utf-8"))
    self_proof = json.loads((PROOF_DIR / "self_scout.json").read_text(encoding="utf-8"))
    problems = check_site(a.site, proof, self_proof)
    if problems:
        print("not uploaded:")
        print("\n".join(f"  {p}" for p in problems))
        return 1
    prefix = ""
    if a.live:
        from .public import prefix as public_prefix

        prefix = public_prefix(make=False)
        why = live_health(a.live, prefix)
        if why:
            print(f"not uploaded: {why}")
            return 1
        print("the live checker answers through the tunnel; the paste box will use it")
    dest = stage(a.site, live=a.live, prefix=prefix)
    print(f"checked {a.site}: {len(FILES)} files, cards equal the proof run of {proof['made_at']}; staged in {dest}")
    if not (a.preview or a.prod):
        print("nothing uploaded (pass --preview or --prod)")
        return 0
    urls = vercel(dest, prod=a.prod)
    print(f"{'public' if a.prod else 'preview (Vercel login needed)'}: {urls[0]}")
    for u in urls[1:]:
        print(f"  alias: {u}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
