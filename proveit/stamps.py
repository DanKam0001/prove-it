"""Stamps, exactly as rules.md section 5 words them. Every threshold comes in through `Rules`."""
from __future__ import annotations

import math

from .rules import Rules

SUPPORTED = "SUPPORTED"
CONTRADICTED = "CONTRADICTED"
TOO_FEW = "TOO FEW ROUNDS"
CANT = "CAN'T OBSERVE"
NOT_A_TELL = "TRUE BUT NOT A TELL"
STALE = "STALE"
LEGEND = (SUPPORTED, CONTRADICTED, TOO_FEW, CANT)

# The coach's call: the same verdict in game-plan words. The stamp stays on the card as the evidence.
PLAN = "PLAN FOR IT"
WRONG = "WRONG"
EVERY_TEAM = "EVERY TEAM DOES IT"
CHANGED = "CHANGED LATELY"
CANT_TELL = "CAN'T TELL YET"
VOD = "CHECK THE VOD"
CALL = {SUPPORTED: PLAN, CONTRADICTED: WRONG, NOT_A_TELL: EVERY_TEAM, STALE: CHANGED, TOO_FEW: CANT_TELL, CANT: VOD}
CALL_ORDER = (PLAN, WRONG, CHANGED, EVERY_TEAM, CANT_TELL, VOD)


def call(stamp: str) -> str:
    """The call for a stamp; a stamp with no call (a data error) is its own call."""
    return CALL.get(stamp, stamp)


def wilson(x: int, n: int, z: float) -> tuple[float, float]:
    p = x / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def target(claim: dict, rules: Rules) -> float | None:
    """The rate a claim asserts (None for claims judged against the league)."""
    if claim["op"] in ("at_least", "at_most"):
        return rules.quantifiers[claim["q"]]
    if claim["op"] == "about":
        return claim["value"]
    return None


def core(x: int, n: int, claim: dict, base: float | None, rules: Rules) -> tuple[str, float | None, float | None, str]:
    """(stamp, lo, hi, why) before the TRUE BUT NOT A TELL and STALE steps."""
    if n < rules.sample_floor:
        return TOO_FEW, None, None, f"{n} rounds, fewer than the {rules.sample_floor} a verdict needs"
    lo, hi = wilson(x, n, rules.z)
    op = claim["op"]
    t = target(claim, rules)
    if op == "at_least":
        if lo >= t:
            return SUPPORTED, lo, hi, f"the whole interval is at or above {t:g}"
        if hi < t:
            return CONTRADICTED, lo, hi, f"the whole interval is below {t:g}"
        return TOO_FEW, lo, hi, f"the interval still straddles {t:g}"
    if op == "at_most":
        if hi <= t:
            return SUPPORTED, lo, hi, f"the whole interval is at or below {t:g}"
        if lo > t:
            return CONTRADICTED, lo, hi, f"the whole interval is above {t:g}"
        return TOO_FEW, lo, hi, f"the interval still straddles {t:g}"
    if op == "about":
        if lo <= t <= hi:
            return SUPPORTED, lo, hi, f"{t:.3f} is inside the interval"
        return CONTRADICTED, lo, hi, f"{t:.3f} is outside the interval"
    if base is None:
        return TOO_FEW, lo, hi, "no league rounds to compare with"
    above = op == "above_league"
    if (lo > base) if above else (hi < base):
        return SUPPORTED, lo, hi, f"the whole interval is {'above' if above else 'below'} the league rate"
    if (hi < base) if above else (lo > base):
        return CONTRADICTED, lo, hi, f"the whole interval is {'below' if above else 'above'} the league rate"
    return TOO_FEW, lo, hi, "the interval still contains the league rate"


def not_a_tell(lo, hi, claim: dict, base: float | None) -> bool:
    """A threshold claim that holds, where the league does it at least as often: the league rate is inside the team's
    interval or beyond it on the claim's own side (at or above lo for "at least", at or below hi for "at most")."""
    if base is None:
        return False
    return (claim["op"] == "at_least" and base >= lo) or (claim["op"] == "at_most" and base <= hi)


def final(stamp: str, lo, hi, claim: dict, base: float | None, recent_stamp: str | None) -> str:
    out = stamp
    if stamp == SUPPORTED and not_a_tell(lo, hi, claim, base):
        out = NOT_A_TELL
    if recent_stamp is not None and {stamp, recent_stamp} == {SUPPORTED, CONTRADICTED}:
        out = STALE
    return out
