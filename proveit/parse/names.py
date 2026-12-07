"""Team names as people write them, mapped to the names in the data.

An alias can stand for more than one team (C9 is Cloud9 in VCT and Cloud9 GC in Game Changers). The team the document
is about decides; with no hint the first candidate (the VCT team) is used and the chip shows it.
"""
from __future__ import annotations

import re
import unicodedata

ALIASES: dict[str, list[str]] = {
    "cloud9": ["Cloud9", "Cloud9 GC"], "c9": ["Cloud9", "Cloud9 GC"], "cloud 9": ["Cloud9", "Cloud9 GC"],
    "cloud9 gc": ["Cloud9 GC"], "c9 gc": ["Cloud9 GC"],
    "100 thieves": ["100 Thieves", "100 Thieves GC"], "100t": ["100 Thieves", "100 Thieves GC"],
    "100 thieves gc": ["100 Thieves GC"], "100t gc": ["100 Thieves GC"],
    "evil geniuses": ["Evil Geniuses", "Evil Geniuses (2)"], "eg": ["Evil Geniuses", "Evil Geniuses (2)"],
    "g2": ["G2 Esports", "G2 Gozen"], "g2 esports": ["G2 Esports"], "g2 gozen": ["G2 Gozen"],
    "gen.g": ["Gen.G", "Gen.G GC"], "geng": ["Gen.G", "Gen.G GC"], "gen.g gc": ["Gen.G GC"],
    "kru": ["KRÜ Esports", "VISA KRÜ Blaze"], "kru esports": ["KRÜ Esports"], "kru blaze": ["VISA KRÜ Blaze"],
    "visa kru blaze": ["VISA KRÜ Blaze"],
    "liquid": ["Team Liquid", "Team Liquid Visa"], "team liquid": ["Team Liquid", "Team Liquid Visa"],
    "tl": ["Team Liquid", "Team Liquid Visa"], "liquid brazil": ["Team Liquid Visa"],
    "team liquid brazil": ["Team Liquid Visa"], "team liquid visa": ["Team Liquid Visa"],
    "leviatan": ["Leviatán Esports", "Leviatan"], "lev": ["Leviatán Esports", "Leviatan"],
    "leviatan esports": ["Leviatán Esports"],
    "mibr": ["MIBR (1)", "Made In Brazil"], "made in brazil": ["Made In Brazil"],
    "loud": ["LOUD (1)"], "furia": ["FURIA"], "nrg": ["NRG"],
    "sentinels": ["Sentinels", "SEN Otters"], "sen": ["Sentinels", "SEN Otters"], "sen otters": ["SEN Otters"],
    "karmine corp": ["Karmine Corp GC"], "karmine": ["Karmine Corp GC"], "kc": ["Karmine Corp GC"],
    "shopify rebellion": ["Shopify Rebellion Gold"], "shopify": ["Shopify Rebellion Gold"],
    "sr": ["Shopify Rebellion Gold"], "srg": ["Shopify Rebellion Gold"],
    "paper rex": ["Paper Rex"], "prx": ["Paper Rex"], "fnatic": ["Fnatic"], "fnc": ["Fnatic"],
    "rex regum qeon": ["Rex Regum Qeon"], "rrq": ["Rex Regum Qeon"],
    "bilibili gaming": ["Bilibili Gaming"], "bilibili": ["Bilibili Gaming"], "blg": ["Bilibili Gaming"],
    "xi lai gaming": ["Xi Lai Gaming"], "xlg": ["Xi Lai Gaming"],
    "team heretics": ["Team Heretics"], "heretics": ["Team Heretics"], "th": ["Team Heretics"],
    "wolves": ["WOLVES ESPORTS"], "wolves esports": ["WOLVES ESPORTS"], "xipto": ["Xipto Esports"],
    "xipto esports": ["Xipto Esports"], "flyquest": ["FlyQuest Red"], "flyquest red": ["FlyQuest Red"],
    "drx": ["DRX Changers"], "giantx": ["GIANTX (2)"], "gentle mates": ["Gentle Mates (2)"],
    "falcons": ["Team Falcons Vega"], "team falcons": ["Team Falcons Vega"], "kru blaze gc": ["VISA KRÜ Blaze"],
}
# Short aliases that are also ordinary words or letters: only matched in capitals.
CAPS_ONLY = {"eg", "sr", "th", "tl", "lev", "sen", "kc", "drx"}


def fold(s: str) -> str:
    """Lower case without accents: 'KRÜ' and 'Kru' both become 'kru'."""
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c))


class TeamIndex:
    def __init__(self, known_teams=None):
        self.cands: dict[str, list[str]] = {k: list(v) for k, v in ALIASES.items()}
        for t in known_teams or []:
            name = t.strip()
            if len(re.sub(r"\W", "", name)) < 3:
                continue  # ':3', '^-^' and the like cannot be told apart from text
            self.cands.setdefault(fold(name), [name])
            base = re.sub(r"\s*\(\d\)$", "", name)
            if base != name:
                self.cands.setdefault(fold(base), [name])
        if known_teams:
            known = {t.strip() for t in known_teams}
            for k in list(self.cands):
                self.cands[k] = [c for c in self.cands[k] if c in known] or self.cands[k]
        keys = sorted(self.cands, key=len, reverse=True)
        self._re = re.compile(r"(?<![\w.])(" + "|".join(re.escape(k) for k in keys) + r")(?![\w])(?:['’]s?)?")

    def find(self, text: str) -> list[tuple[int, int, str, list[str]]]:
        """Every team mention: (start, end, text as written, candidate names)."""
        folded = fold(text)
        out = []
        for m in self._re.finditer(folded):
            key = m.group(1)
            written = text[m.start(1):m.end(1)]
            if key in CAPS_ONLY and written != written.upper():
                continue
            if not written[:1].isupper() and not re.search(r"\d", key):
                continue  # in lower case it is an ordinary word ('sentinels' the role, 'mix', 'loud')
            out.append((m.start(), m.end(), written, self.cands[key]))
        return out


class PlayerIndex:
    """Player names from the rosters, to spot a sentence that is about one player rather than the team."""

    # Words a sentence often opens with; a player who goes by one of them is not taken as a player there.
    COMMON = set("""the they their them team teams both after before when while with this that these those starting
        despite apart just however also still then and but so if once even only not no yes all some most many few every
        each one two three first second last next early late today now here there what why how where map maps round
        rounds less will can may might must should would could again ever never always often usually rarely""".split())

    def __init__(self, known_players=None, reserved=()):
        skip = self.COMMON | {fold(w) for w in reserved}
        self.exact: set[str] = set()
        self.lower: set[str] = set()
        for p in known_players or []:
            p = (p or "").strip()
            if len(p) < 3 or fold(p) in skip:
                continue
            self.exact.add(p)
            if len(p) >= 5:  # long names are safe to match in any case ('aspas', 'Aspas')
                self.lower.add(fold(p))

    def opens(self, sentence: str) -> str | None:
        """The player a sentence opens with, if any."""
        m = re.match(r"\s*(?:(?:however|but|and|then|meanwhile|also|still)\s*,?\s+)?([\w.\-]+)", sentence, re.I)
        if not m:
            return None
        w = m.group(1).rstrip(".")
        return w if w in self.exact or fold(w) in self.lower else None


def pick(cands: list[str], context: list[str]) -> str:
    """The candidate the document is about, else the first."""
    for c in context:
        if c in cands:
            return c
    return cands[0]
