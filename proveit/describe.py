"""Plain words for a reading and its verdict, so a card says what was counted without reading the SQL."""
from __future__ import annotations

from . import abilities, stamps
from .rules import load_rules

BUY_WORDS = {"eco": "eco", "semi-eco": "semi-eco", "semi-buy": "semi-buy", "full": "full-buy", "pistol": "pistol"}
AFTER_WORDS = {"pistol_win": "after a pistol win", "pistol_loss": "after a pistol loss",
               "pistol_and_post_pistol_win": "after winning the pistol and the next round",
               "round_win": "after a round win", "round_loss": "after a round loss", "eco": "after their own eco"}
ROUND_WORDS = {"pistol": "pistol", "post-pistol": "post-pistol", "bonus": "bonus", "regular": "regular",
               "overtime": "overtime"}


def _buys(v) -> str:
    return "/".join(BUY_WORDS.get(b, b) for b in v)


def _a(word: str) -> str:
    return f"{'an' if word[:1].lower() in 'aeiou' else 'a'} {word}"


def scope(r: dict, rules=None) -> str:
    """The rounds (or maps) a reading counts, e.g. 'Cloud9 attack post-pistol rounds after a pistol win, with a plant'."""
    unit = r.get("unit") or "round"
    m = r["measure"]
    words = [r["team"]]
    if unit == "pool":
        rules = rules or load_rules()
        return f"maps in {r['team']}'s pool (played at least {rules.pool['min_games']} times in a league)"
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
        if m.get("agent"):
            words.append(f"with {m['agent'].title()}")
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
        "first_death": "died first", "map_pool": "with a winning record",
    }.get(k) or {
        "site": lambda: f"planted {str(m.get('site')).upper()}",
        "fk_weapon": lambda: f"opened with the {str(m.get('weapon')).title()}",
        "has_weapon": lambda: _who(m) + f"had {_a(str(m.get('weapon')).title())}",
        "cast": lambda: _who(m) + f"used {abilities.words(m.get('abilities') or [])}" + _when(m),
        "plant_time": lambda: f"planted {m.get('window')}",
        "buy": lambda: f"were on {_a(_buys(m.get('buy') or []))}",
        "opp_buy": lambda: f"faced {_a(_buys(m.get('buy') or []))}",
        "agents": lambda: "played " + " + ".join(a.title() for a in m.get("all") or []),
        "role_count": lambda: _role_words(m),
    }[k]()


def _who(m: dict) -> str:
    return f"their {m['agent'].title()} " if m.get("agent") else ""


def _when(m: dict) -> str:
    t = m.get("to_s")
    when = "" if t is None else " in the buy phase" if t <= 0 else f" in the first {t:g} s"
    return when + (" after the plant" if m.get("after_plant") else "")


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
    unit = {"map": "maps", "pool": "pool maps"}.get(v.get("unit"), "rounds")
    e = event(r["measure"])
    if v.get("unit") == "pool":
        return f"Pool maps with a winning record: {v['x']} of {v['n']}"
    return f"{e[:1].upper()}{e[1:]} in {v['x']} of {v['n']} {unit}"  # not capitalize(): it lowers the site letter


def _pct(v: float) -> str:
    return f"{v * 100:.0f}%"


def _wanted(c: dict, rules) -> str:
    """What the line claimed, in the action's percent words: '"often" (at least 35%)'."""
    if c["op"] in ("at_least", "at_most"):
        return f"\"{c['q'].replace('_', ' ')}\" ({c['op'].replace('_', ' ')} {_pct(rules.quantifiers[c['q']])})"
    if c["op"] == "about":
        return f"about {_pct(c['value'])}"
    return "above the league" if c["op"] == "above_league" else "below the league"


def prepare(r: dict, v: dict, rules) -> str:
    """The call's one-line action, from the verdict's own numbers. A template, no model."""
    st = v["stamp"]
    if st == stamps.CANT:
        if v.get("reason") == "in the data, no detector yet":
            return f"Check the VOD: {v.get('what')} is in the data, but Prove It does not count it yet."
        return f"Check the VOD: the data cannot show {v.get('what')}."
    unit = {"map": "maps", "pool": "pool maps"}.get(v.get("unit"), "rounds")
    h = headline(r, v)
    h = h[:1].lower() + h[1:]
    rate = f" ({_pct(v['rate'])})" if v.get("rate") is not None else ""
    league = (f"the league's {_pct(v['base'])} ({v['base_x']} of {v['base_n']})"
              if v.get("base") is not None else "")
    if st == stamps.CONTRADICTED:
        op = r["claim"]["op"]
        if op in ("above_league", "below_league") and league:
            return f"Don't plan for it: {h}{rate}, {'below' if op == 'above_league' else 'above'} {league}."
        return f"Don't plan for it: {h}{rate}, not {_wanted(r['claim'], rules)}."
    if st == stamps.NOT_A_TELL:
        inside = v["lo"] <= v["base"] <= v["hi"]
        return (f"No special plan: it is true{rate}, but {league} is "
                f"{'inside' if inside else 'beyond'} this team's 90% range {_pct(v['lo'])}-{_pct(v['hi'])}, so plan "
                "for it as for any team.")
    if st == stamps.STALE:
        rc = v["recent"]
        return (f"Plan from the last {rules.recent_days} days: {rc['x']} of {rc['n']} {unit} since {rc['since']}, "
                f"which on its own says {stamps.call(rc['stamp'])}.")
    if st == stamps.TOO_FEW:
        if v["n"] < rules.sample_floor:
            more = f"; {league} is the better guide for now" if league else ""
            return f"Don't build a plan on it yet: {v['n']} {unit}, a verdict needs {rules.sample_floor}{more}."
        t = v.get("target")
        if t is None and v.get("base") is None:
            return f"Can't tell yet: {h}, and there are no league {unit} to compare with."
        mark = _pct(t) if t is not None else league
        return (f"Can't tell yet: {h}{rate}; the 90% range {_pct(v['lo'])}-{_pct(v['hi'])} "
                f"still includes {mark}.")
    vs = f", against {league}" if league else ""
    return f"Plan for it: {h}{rate}{vs}."
