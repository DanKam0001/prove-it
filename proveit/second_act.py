"""The second act: an LLM-written scouting report, made once, frozen in eval/second_act/, then stamped line by line.

    python -m proveit.second_act              # stamp the frozen report -> proof_results/second_act.json
    python -m proveit.second_act --generate   # once: send prompt.txt to the model named in PROVEIT_LLM_URL/_MODEL
    python -m proveit.second_act --freeze FILE --model NAME --date YYYY-MM-DD   # once: a report made elsewhere

The model gets prompt.txt as its only message: no field list, no round, no count. Prove It has no paid model; the
endpoint is any OpenAI-compatible one the person running this names (a local model works), with a key from
PROVEIT_LLM_KEY if it needs one. The report is stored as the model wrote it. --generate and --freeze refuse when
report.json exists, and a check refuses when prompt.txt has changed since the report was made.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from .config import ROOT

ACT_DIR = ROOT / "eval" / "second_act"
PROMPT = ACT_DIR / "prompt.txt"
REPORT = ACT_DIR / "report.json"


class ActError(Exception):
    pass


def prompt_text() -> str:
    return PROMPT.read_text(encoding="utf-8")


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def freeze(text: str, model: str, made_on: str, how: str) -> dict:
    """Store a report as written, beside the hash of the prompt it answers. Never overwrites one."""
    if REPORT.exists():
        raise ActError(f"{REPORT.relative_to(ROOT).as_posix()} already exists: a frozen report is never remade")
    rep = {"model": model, "generated_on": made_on, "how": how, "prompt_file": PROMPT.relative_to(ROOT).as_posix(),
           "prompt_sha256": _sha(prompt_text()), "report": text.strip() + "\n"}
    REPORT.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return rep


def generate(env=os.environ, post=None) -> dict:
    """One call to an OpenAI-compatible chat endpoint with the prompt as the only message."""
    url, model = env.get("PROVEIT_LLM_URL"), env.get("PROVEIT_LLM_MODEL")
    if not url or not model:
        raise ActError("Set PROVEIT_LLM_URL (an OpenAI-compatible base URL, e.g. a local model's /v1) and "
                       "PROVEIT_LLM_MODEL first.")
    if REPORT.exists():
        raise ActError(f"{REPORT.relative_to(ROOT).as_posix()} already exists: a frozen report is never remade")
    if post is None:
        import httpx
        post = httpx.post
    headers = {"Authorization": f"Bearer {env['PROVEIT_LLM_KEY']}"} if env.get("PROVEIT_LLM_KEY") else {}
    r = post(url.rstrip("/") + "/chat/completions", headers=headers, timeout=600,
             json={"model": model, "messages": [{"role": "user", "content": prompt_text()}]})
    r.raise_for_status()
    out = r.json()
    return freeze(out["choices"][0]["message"]["content"], out.get("model") or model, date.today().isoformat(),
                  "one call to an OpenAI-compatible chat endpoint, the prompt as the only message, the endpoint's "
                  "default sampling")


def frozen() -> dict | None:
    """The frozen report, or None when there is none or prompt.txt changed after it was made."""
    if not REPORT.exists():
        return None
    rep = json.loads(REPORT.read_text(encoding="utf-8"))
    return rep if rep.get("prompt_sha256") == _sha(prompt_text()) else None


def check(client=None) -> dict:
    """Paste the frozen report into /api/check as it is and keep what proof keeps for a card."""
    if not REPORT.exists():
        raise ActError(f"No frozen report yet: {REPORT.relative_to(ROOT).as_posix()}. Make it once with --generate "
                       "or --freeze (eval/second_act/README.md).")
    rep = frozen()
    if rep is None:
        raise ActError("prompt.txt changed after the report was made, so the report no longer answers it.")
    from .proof import _card, _now
    if client is None:
        from fastapi.testclient import TestClient

        from . import app as appmod
        client = TestClient(appmod.app)
    res = client.post("/api/check", json={"text": rep["report"]}).json()
    cards = [_card(c) for c in res.get("cards", [])]
    return {"made_by": "python -m proveit.second_act (POST /api/check)", "made_at": _now(),
            "model": rep["model"], "generated_on": rep["generated_on"], "how": rep["how"],
            "prompt_file": rep["prompt_file"], "prompt_sha256": rep["prompt_sha256"], "error": res.get("error"),
            "stamps": dict(Counter(c["stamp"] for c in cards)), "cards": cards}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    how = ap.add_mutually_exclusive_group()
    how.add_argument("--generate", action="store_true", help="make the report once from PROVEIT_LLM_URL/_MODEL")
    how.add_argument("--freeze", metavar="FILE", help="freeze a report made elsewhere from prompt.txt")
    ap.add_argument("--model", help="with --freeze: the model that wrote it, as its maker names it")
    ap.add_argument("--date", help="with --freeze: the day it was written, YYYY-MM-DD")
    a = ap.parse_args(argv)
    try:
        if a.generate or a.freeze:
            if a.freeze:
                if not (a.model and a.date):
                    ap.error("--freeze needs --model and --date")
                text, day = Path(a.freeze).read_text(encoding="utf-8"), date.fromisoformat(a.date).isoformat()
                rep = freeze(text, a.model, day, "made elsewhere from prompt.txt, pasted into a file and frozen with "
                                                 "--freeze")
            else:
                rep = generate()
            print(f"froze {REPORT.relative_to(ROOT).as_posix()}: {rep['model']}, {rep['generated_on']}")
            return 0
        out = check()
    except ActError as e:
        print(e, file=sys.stderr)
        return 2
    from .proof import _write
    _write("second_act.json", out)
    for c in out["cards"]:
        print(f"{c['stamp']:<20} {c['line']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
