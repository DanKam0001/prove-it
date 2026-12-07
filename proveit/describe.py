"""Plain words for a reading and its verdict, so a card says what was counted without reading the SQL."""
from __future__ import annotations

BUY_WORDS = {"eco": "eco", "semi-eco": "semi-eco", "semi-buy": "semi-buy", "full": "full-buy", "pistol": "pistol"}
AFTER_WORDS = {"pistol_win": "after a pistol win", "pistol_loss": "after a pistol loss",
               "pistol_and_post_pistol_win": "after winning the pistol and the next round"}
ROUND_WORDS = {"pistol": "pistol", "post-pistol": "post-pistol", "bonus": "bonus", "regular": "regular",
               "overtime": "overtime"}


def _buys(v) -> str:
    return "/".join(BUY_WORDS.get(b, b) for b in v)


def _a(word: str) -> str:
    return f"{'an' if word[:1].lower() in 'aeiou' else 'a'} {word}"


def scope(r: dict) -> str:
    """The rounds (or maps) a reading counts, e.g. 'Cloud9 attack post-pistol rounds after a pistol win, with a plant'."""
    unit = r.get("unit") or "round"
    m = r["measure"]
    words = [r["team"]]
    if unit == "map":
        words.append("maps")
    else:
        if r.get("half"):
            words.append(f"half {r['half']}")
        side = r.get("side") or ("attack" if m["kind"] in ("site", "plant_time") else None)
        if side:
            words.append(side)
        if r.get("buy"):
            words.append(_buys(r["buy"]))
        if r.get("round_type"):
            words.append(ROUND_WORDS[r["round_type"]])
        words.append("rounds")
        if r.get("after"):
            words.append(AFTER_WORDS[r["after"]])
        if r.get("opp_buy"):
            words.append(f"against {_a(_buys(r['opp_buy']))}")
        if r.get("planted") or m["kind"] in ("site", "plant_time"):
            words.append("with a plant")
        if m["kind"] == "fk_weapon":
            words.append("where they got the first kill")
    if r.get("map"):
        words.append(f"on {r['map'].title()}")
    if r.get("opponent"):
        words.append(f"vs {r['opponent']}")
    if r.get("recent"):
        words.append("(last 90 days)")
    return " ".join(words)


def event(m: dict) -> str:
    """What made a round (or map) count as a hit."""
    k = m["kind"]
    return {
        "win": "won", "map_win": "won the map", "plant": "planted", "first_kill": "got the first kill",
        "first_death": "died first",
    }.get(k) or {
        "site": lambda: f"planted {str(m.get('site')).upper()}",
        "fk_weapon": lambda: f"opened with the {str(m.get('weapon')).title()}",
        "has_weapon": lambda: f"had {_a(str(m.get('weapon')).title())}",
        "plant_time": lambda: f"planted {m.get('window')}",
        "buy": lambda: f"were on {_a(_buys(m.get('buy') or []))}",
        "opp_buy": lambda: f"faced {_a(_buys(m.get('buy') or []))}",
        "agents": lambda: "played " + " + ".join(a.title() for a in m.get("all") or []),
        "role_count": lambda: _role_words(m),
    }[k]()


def _role_words(m: dict) -> str:
    lo, hi, role = m.get("min"), m.get("max"), m.get("role")
    if lo is not None and hi is not None:
        n = str(lo) if lo == hi else f"{lo}-{hi}"
    elif lo is not None:
        n = f"{lo}+"
    else:
        n = "0" if hi == 0 else f"at most {hi}"
    return f"ran {n} {role}{'' if n == '1' else 's'}"


def claim_words(c: dict, quantifiers: dict[str, float]) -> str:
    op = c["op"]
    if op == "at_least":
        return f"at least {quantifiers[c['q']]:g} ({c['q'].replace('_', ' ')})"
    if op == "at_most":
        return f"at most {quantifiers[c['q']]:g} ({c['q'].replace('_', ' ')})"
    if op == "about":
        return f"about {c['value']:.3f}"
    return "above the league rate" if op == "above_league" else "below the league rate"


def headline(r: dict, v: dict) -> str:
    unit = "maps" if v.get("unit") == "map" else "rounds"
    e = event(r["measure"])
    return f"{e[:1].upper()}{e[1:]} in {v['x']} of {v['n']} {unit}"  # not capitalize(): it lowers the site letter
