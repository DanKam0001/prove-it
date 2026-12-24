"""Check eval/hunches.jsonl.

Offline (always): every line has the fields the scorer needs, ids are unique, public lines carry a URL and capture
date, hand readings use the shared vocabulary.

    python eval/validate_hunches.py           # offline checks
    python eval/validate_hunches.py --web     # also re-fetch each public URL and check the quote is on the page

The web check compares text after collapsing whitespace and straightening quotes and dashes; nothing else is changed.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

HUNCHES = Path(__file__).with_name("hunches.jsonl")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

FILTERS = {"opponent", "side", "map", "half", "round_type", "after", "buy", "opp_buy", "planted", "recent"}
SIDES = {None, "attack", "defense"}
ROUND_TYPES = {None, "pistol", "post-pistol", "bonus"}
AFTER = {None, "pistol_win", "pistol_loss", "pistol_and_post_pistol_win"}
BUYS = {"eco", "semi-eco", "semi-buy", "full"}
MEASURES = {"win", "map_win", "map_pool", "plant", "site", "first_kill", "first_death", "fk_weapon", "has_weapon", "plant_time",
            "buy", "opp_buy", "agents", "role_count"}
OPS = {"at_least", "at_most", "about", "above_league", "below_league"}
REASONS = {"not in the data", "in the data, no detector yet", "about a player"}


def check_reading(h: dict) -> list[str]:
    if not h.get("observable"):
        return [] if h.get("reason") in REASONS and h.get("what") else [f"bad unobservable reading {h}"]
    errs = []
    if not h.get("team"):
        errs.append("no team")
    missing = FILTERS - set(h)
    if missing:
        errs.append(f"missing filters {sorted(missing)}")
    if h.get("side") not in SIDES or h.get("round_type") not in ROUND_TYPES or h.get("after") not in AFTER:
        errs.append("bad side/round_type/after")
    for k in ("buy", "opp_buy"):
        if h.get(k) is not None and not set(h[k]) <= BUYS:
            errs.append(f"bad {k}")
    if h.get("unit") not in ("round", "map", "pool"):
        errs.append("bad unit")
    if (h.get("measure") or {}).get("kind") not in MEASURES:
        errs.append("bad measure")
    if (h.get("unit") == "pool") != ((h.get("measure") or {}).get("kind") == "map_pool"):
        errs.append("map pool needs pool unit and measure")
    if h.get("unit") == "pool" and any(h.get(k) for k in FILTERS - {"recent"}):
        errs.append("pool cannot have map, opponent or round filters")
    c = h.get("claim") or {}
    if c.get("op") not in OPS or (c["op"] in ("at_least", "at_most") and not c.get("q")) or \
            (c["op"] == "about" and not 0 <= c.get("value", -1) <= 1):
        errs.append(f"bad claim {c}")
    return errs


def norm(s: str) -> str:
    s = html.unescape(s)
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-"), ("\xa0", " ")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def page_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    raw = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    return norm(re.sub(r"(?s)<[^>]+>", " ", raw))


def on_page(quote: str, text: str) -> bool:
    q = norm(quote)
    # tags inside a sentence can leave a space before punctuation or drop one between words
    squash = lambda s: re.sub(r"\s+([.,;:!?'])", r"\1", s).replace(" ", "")  # noqa: E731
    return q in text or squash(q) in squash(text)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--web", action="store_true")
    args = ap.parse_args(argv)
    items = [json.loads(line) for line in HUNCHES.read_text(encoding="utf-8").splitlines() if line.strip()]
    errs = []
    ids = [it["id"] for it in items]
    if len(ids) != len(set(ids)):
        errs.append("duplicate ids")
    for it in items:
        if it["source"] not in ("public", "constructed"):
            errs.append(f"{it['id']}: bad source")
        if it["source"] == "public" and not (it.get("url") and it.get("captured") and it.get("text")):
            errs.append(f"{it['id']}: public line without url/captured/text")
        if not it.get("hand"):
            errs.append(f"{it['id']}: no hand reading")
        if "hand_before" in it or "relabelled" in it:
            relabelled = it.get("relabelled") or {}
            if not it.get("hand_before") or not relabelled.get("on") or not relabelled.get("why"):
                errs.append(f"{it['id']}: incomplete relabel metadata")
        for h in it.get("hand", []):
            errs += [f"{it['id']}: {e}" for e in check_reading(h)]
    pub = sum(it["source"] == "public" for it in items)
    print(f"{len(items)} lines: {pub} public, {len(items) - pub} constructed; "
          f"{sum(len(it['hand']) for it in items)} hand readings")
    if args.web:
        pages: dict[str, str] = {}
        for it in items:
            if it["source"] != "public":
                continue
            try:
                if it["url"] not in pages:
                    pages[it["url"]] = page_text(it["url"])
                    time.sleep(1)
                ok = on_page(it["text"], pages[it["url"]])
            except Exception as e:  # network trouble is reported, not fatal
                print(f"  {it['id']}: fetch failed ({e})")
                continue
            print(f"  {it['id']}: {'on page' if ok else 'NOT ON PAGE'}")
            if not ok:
                errs.append(f"{it['id']}: quote not on page")
    for e in errs:
        print("ERROR", e)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
