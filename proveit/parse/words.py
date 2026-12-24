"""Word tables for the parser.

Quantifier and strength words are read from the table in rules.md section 4, so the parser and the rules cannot
drift apart. Everything else here names a value of a FIELDS.md field, or something the data cannot show.
"""
from __future__ import annotations

import re
from functools import lru_cache

from ..config import RULES_PATH

# rules.md writes the league comparison as "above" / "below"; these stems also catch dominate/dominated/excelled...
_STEMS = {"dominant": r"domina(?:n|t)\w*", "excels": r"excel\w*", "struggles": r"struggl\w*",
          "strong": r"strong(?:er|est|ly)?", "weak": r"weak(?:er|est|ly)?", "poor": r"poor(?:ly)?",
          "bad": r"bad(?:ly)?", "great": r"great(?:er|est|ly)?", "good": r"good", "best": r"best", "worst": r"worst"}


@lru_cache(maxsize=1)
def claim_words() -> tuple[tuple[re.Pattern, dict, str], ...]:
    """(pattern, claim, word) for every word in rules.md section 4, longest first."""
    return _claim_words(pool=False)


@lru_cache(maxsize=1)
def pool_claim_words() -> tuple[tuple[re.Pattern, dict, str], ...]:
    return _claim_words(pool=True)


def _claim_words(pool: bool) -> tuple[tuple[re.Pattern, dict, str], ...]:
    text = RULES_PATH.read_text(encoding="utf-8")
    sec = text.split("## 4. Word meanings", 1)[1].split("\n## ", 1)[0]
    out = []
    for row in sec.splitlines():
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        if len(cells) != 3 or cells[0].startswith(("Word", "---")):
            continue
        words, op, rate = cells
        if ("(with map pool)" in words) != pool:
            continue
        rate = rate.strip("`")
        if op in ("at least", "at most"):
            claim = {"op": op.replace(" ", "_"), "q": rate}
        elif op in ("above", "below"):
            claim = {"op": f"{op}_league"}
        else:
            continue  # numbers are read by the number grammar
        for w in re.sub(r"\(.*?\)", "", words).split(","):
            w = w.strip()
            if not w or w.startswith(("no quantifier", "negated", "a number")):
                continue
            if not pool and w in _STEMS:
                pat = _STEMS[w]
            elif w == "can":
                pat = r"can(?!['’]t|not)"
            else:
                pat = r"\s+".join(map(re.escape, w.split()))
            out.append((re.compile(rf"\b(?:{pat})\b"), claim, w))
    out.sort(key=lambda t: -len(t[2]))
    return tuple(out)


NEGATION = re.compile(r"\b(?:not|no longer|unable to|fail(?:s|ed)? to|\w+n['’]t|cannot)\b")

NUMBER_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen".split())}
ORDINALS = {w: i + 1 for i, w in enumerate(
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth".split())}
_NUM = r"(\d+|" + "|".join(list(NUMBER_WORDS) + list(ORDINALS)) + r")"
PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s?%")
X_OF_Y = re.compile(rf"\b{_NUM}\s+(?:of|out of|in)\s+(?:the\s+|their\s+|its\s+)?(?:last\s+)?{_NUM}\b")
SLASH = re.compile(r"\b(\d+)\s?/\s?(\d+)\b")
SCORE = re.compile(r"(?<![\d.])(\d{1,2})\s?[-–]\s?(\d{1,2})(?![\d%])")


def number(tok: str) -> int:
    tok = tok.lower()
    if tok.isdigit():
        return int(tok)
    return NUMBER_WORDS.get(tok, ORDINALS.get(tok, 0))


# ---------------------------------------------------------------- field values

SIDE_WORDS = {
    "attack": r"attack(?:s|ing|er|ers)?|offen[cs]e|offensive|t[- ]side",
    "defense": r"defen[cs]e|defen[cs]ive|defend(?:s|ing|er|ers)?|ct[- ]side",
}
WEAPON_WORDS = {"op": "operator", "ops": "operator", "awp": "operator", "sheriffs": "sheriff"}
ROLE_WORDS = {"duelist": "duelist", "initiator": "initiator", "controller": "controller", "smoker": "controller",
              "sentinel": "sentinel"}
ROLE_COUNT = {"zero": (None, 0), "no": (None, 0), "0": (None, 0), "one": (1, 1), "single": (1, 1), "1": (1, 1),
              "two": (2, None), "double": (2, None), "2": (2, None), "three": (3, None), "triple": (3, None),
              "3": (3, None)}
RECENT = re.compile(r"\b(?:recent(?:ly)?|lately|these days|of late|nowadays|this (?:split|stage|season))\b")

# Words that only ever describe play the data cannot show. A line naming one of these is that thing, whatever else
# it says (rules.md section 5, CAN'T OBSERVE).
NOT_IN_DATA_LINE = [
    (r"\bfak(?:e|es|ed|ing)\b", "fakes"),
    (r"\bcomms?\b|\bcommunicat\w*", "comms"),
    (r"\b(?:shot[- ]?call\w*|calling|igl\w*|in-game lead\w*)\b", "shot-calling"),
    (r"\bdecision\w*", "decisions"),
    (r"\bplan(?:s|ned|ning)?\b|\bgame ?plan\b", "plans"),
    (r"\binten(?:t|tion|tions|d|ds)\b", "intent"),
    (r"\bban(?:s|ned|ning)?\b|\bveto(?:es|ed)\b|\bmap veto\b", "map bans"),
    (r"\bmentality\b|\bconfiden(?:ce|t)\b|\bcomposure\b|\btilt(?:ed)?\b|\bnerv(?:es|ous)\b", "mentality"),
    (r"\bthreat\b|\bforc(?:e|es|ed|ing)\s+(?:\w+\s+){1,3}to\s+(?!buy\b)", "why a team played the way it did"),
    (r"\bmistakes?\b|\bexploit(?:s|ed|ing)?\b", "the opponent's mistakes"),
    (r"\bchas(?:e|es|ed|ing)\s+(?:the\s+)?kills?\b", "intent (chasing kills)"),
    (r"\banti['’]?d\b|\banti[- ]?strat\w*", "anti-strats"),
    # Line-level on purpose (tried clause-level 8 Dec): in long model-written lines the rest of the clause lost its
    # context ("after losing it", "rather than force") and was misread, which is worse than refusing the line.
    (r"\baggress\w*|\bchao(?:s|tic)\b|\bdisciplin\w*|\bpassive\b", "playstyle"),
]
# Things the data records but no detector reads yet: they refuse only the clause they are in.
NO_DETECTOR = [
    (r"\blurk\w*", "lurks"),
    (r"\brotat(?:e|es|ed|ing|ion|ions)\b", "rotations"),
    (r"\bset-?ups?\b", "setups"),
    (r"\bstack(?:s|ed|ing)?\b", "stacks"),
    (r"\bprotect\w*\s+(?:\w+\s+){0,2}leads?\b|\bclos(?:e|es|ed|ing) out\b", "protecting a lead"),
    (r"\bdefault\w*|\bfast[- ]paced\b|\bfast hits?\b", "pace (fast hits and default rounds)"),
    (r"\btrad(?:e|es|ed|ing)\b", "trades"),
    (r"\bmid[- ]?round\b", "mid-round decisions"),
    # mid only: "prodding for map control" is how writers describe a slow attack, which the plant clock does check
    (r"\bmid[- ]?control\b", "mid control"),
    # "no strong lean", "split their attack between both sites": plants by site are in the data, but "even" has no
    # threshold in rules.md, so the clause is refused rather than read as "usually A" and "usually B"
    (r"\bno\s+(?:strong\s+|clear\s+|real\s+|big\s+|obvious\s+)?(?:site\s+)?(?:lean|preference|bias)\b|"
     r"\bsplit(?:s|ting)?\s+(?:\w+\s+){0,3}?(?:evenly\s+)?(?:between|across)\s+(?:both|the|two|all|each)\b|"
     r"\beven(?:ly)?[- ]split\b|\bsplit(?:s|ting)?\s+(?:\w+\s+){0,2}?evenly\b",
     "an even split between sites (name one site and a rate instead)"),
]
NOT_IN_DATA_CLAUSE = {"mid-round decisions"}
PLAYER_PRONOUN = re.compile(r"(?:^|[,;.]\s*|\b(?:and|but|then|while)\s+)(?:he|she)\b|\b(?:he|she)\s+(?:\w+ly\s+)?"
                            r"(?:is|was|has|had|gets|got|ripped|plays|played|holds|held|went|goes|takes|took)\b")
