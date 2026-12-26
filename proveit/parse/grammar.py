"""The claim grammar: a scouting line in, readings out.

Deterministic: the same paste always gives the same readings. A reading uses FIELDS.md fields only; anything the
grammar cannot map becomes a CAN'T OBSERVE reading with the reason in words. How a line is read is rules.md section
5b; what the quantifier and strength words mean is section 4 (read by words.claim_words, not copied here).
"""
from __future__ import annotations

import re
from functools import lru_cache

from .. import abilities as A
from .. import vocab
from ..rules import load_rules
from . import words as W
from .names import ALIASES, PlayerIndex, TeamIndex, fold, pick

NOT_IN_DATA = "not in the data"
NO_DETECTOR = "in the data, no detector yet"
PLAYER = "about a player"
NOT_READ = "not read"
NO_TEAM = "no team named"

USUALLY = {"op": "at_least", "q": "usually"}
NEGATED = {"op": "at_most", "q": "not_usually"}
WIN = {"kind": "win"}
MAP_WIN = {"kind": "map_win"}

# ---------------------------------------------------------------- patterns

_W = sorted(set(vocab.WEAPONS) | set(W.WEAPON_WORDS), key=len, reverse=True)
WEAPON = r"(" + "|".join(_W) + r")s?"
_AG = sorted(vocab.AGENTS, key=len, reverse=True)
AGENT = re.compile(r"(?<![\w/])(" + "|".join(re.escape(a) for a in _AG) + r")(?![\w/])")
AGENT_AND = re.compile(r"(?<![\w/])(" + "|".join(re.escape(a) for a in _AG) + r")\s+and\s+(?=(?:" +
                       "|".join(re.escape(a) for a in _AG) + r")(?![\w/]))", re.I)
# "A-site and B-site executes": one noun phrase naming two sites, not two clauses; a clause naming two sites is refused
SITE_PAIR = re.compile(r"\b([ABC])((?:[- ]sites?)?)\s+(and|or|&|\+)\s+([ABC])(?:[- ]sites?)?\b(?!['’\-])")
MAP = re.compile(r"\b(" + "|".join(vocab.MAPS) + r")\b", re.I)
AMBIGUOUS_MAPS = {"split", "bind", "breeze", "sunset", "summit", "haven"}  # ordinary words in lower case
MAP_POOL = re.compile(r"\bmap\s+pool\b")
POOL_CONDITION = re.compile(
    r"\b(?:sides?|half|halves|rounds?|pistols?|bonus|overtime|buys?|buying|bought|ecos?|sav(?:e|es|ed|ing)|"
    r"forc(?:e|es|ed|ing)|opponents?|enemies|enemy|against|versus|vs|plant(?:s|ed|ing)?|retak(?:e|es|ing))\b")

SENTENCE = re.compile(r"(?<=[.!?])\s+")
CLAUSE_BREAK = re.compile(r"\s*[,;:()]\s*|\s+[-–—]\s+|\s+(?:and|but|then|while|whereas|although|though|so)\s+")
SKIP_CLAUSE = re.compile(r"\s*(?:apart from|except|other than|aside from|besides)\b")
LEAD = set("""however but and then so despite though although while whereas meanwhile also still yet even just now
    today both with when if once as since because the""".split())
BOTH = re.compile(r"\bboth(?:\s+of)?\s+(?:these\s+|the\s+|those\s+)?(?:two\s+)?teams\b|\b(?:these|those|the)\s+two\s+teams\b")
THE_MAP = re.compile(r"\bthe map\b(?!\s+pool)")

AFTER = [
    (r"\b(?:after|when|if|once)\s+(?:they\s+|the team\s+)?(?:winning|win|wins|won|taking|take|takes|took|capturing|"
     r"securing|claiming)\s+(?:the\s+|a\s+)?(?:(first|second)\s+)?pistol(?:\s+rounds?)?\b", "pistol_win"),
    (r"\b(?:after|following)\s+(?:a\s+|the\s+|their\s+)?(?:(first|second)\s+)?pistol(?:\s+round)?\s+(?:wins?|victory)\b",
     "pistol_win"),
    (r"\b(?:after|when|if|once)\s+(?:they\s+|the team\s+)?(?:losing|lose|loses|lost|dropping|drop|drops|dropped)\s+"
     r"(?:the\s+|a\s+)?(?:(first|second)\s+)?pistol(?:\s+rounds?)?\b", "pistol_loss"),
    (r"\b(?:after|following)\s+(?:a\s+|the\s+|their\s+)?(?:(first|second)\s+)?pistol(?:\s+round)?\s+(?:loss|losses|defeat)\b|"
     r"\b(?:after|following)\s+(?:a\s+|the\s+|their\s+)?(?:lost|dropped)\s+(?:(first|second)\s+)?pistol(?:\s+rounds?)?\b",
     "pistol_loss"),
    # rules.md section 1: the previous round of the same half, pistols aside
    (r"\b(?:after|when|if|once)\s+(?:they\s+|the team\s+)?(?:losing|lose|loses|lost|dropping|drop|drops|dropped)\s+"
     r"(?:a\s+|the\s+|one\s+|any\s+|the\s+previous\s+|the\s+last\s+)?(?:gun\s+)?round\b", "round_loss"),
    (r"\b(?:after|following)\s+(?:a\s+|the\s+|their\s+|any\s+)?(?:lost\s+(?:gun\s+)?round|(?:gun\s+)?round\s+loss(?:es)?)\b|"
     r"\b(?:after|following)\s+(?:a\s+)?loss(?:es)?\b(?!\s+(?:of|on|to|in)\b)", "round_loss"),
    (r"\b(?:after|when|if|once)\s+(?:they\s+|the team\s+)?(?:winning|win|wins|won|taking|take|takes|took)\s+"
     r"(?:a\s+|the\s+|one\s+|any\s+|the\s+previous\s+|the\s+last\s+)?(?:gun\s+)?round\b", "round_win"),
    (r"\b(?:after|following)\s+(?:a\s+|the\s+|their\s+|any\s+)?(?:won\s+(?:gun\s+)?round|(?:gun\s+)?round\s+wins?)\b",
     "round_win"),
    (r"\b(?:after|following|coming off)\s+(?:an?\s+|the\s+|their\s+)?(?:own\s+)?(?:eco|save)(?:\s+round)?s?\b|"
     r"\bafter\s+(?:they\s+)?(?:sav(?:e|ed|ing)|eco(?:ed|ing))\b", "eco"),
]
PISTOL_AFTER = ("pistol_win", "pistol_loss")
THRIFTY = r"\bthrift(?:y|ies|s)\b"

PLANT_FAST = (r"\bplant(?:s|ed|ing)?\s+(?:the spike\s+)?(?:\w+\s+)?(?:fast|early|quick(?:ly)?)\b|"
              r"\b(?:fast|early|quick)\s+plants?\b")
PLANT_LATE = (r"\bplant(?:s|ed|ing)?\s+(?:the spike\s+)?(?:\w+\s+)?(?:late|slow(?:ly)?)\b|\b(?:late|slow)\s+plants?\b|"
              r"\bslow\s+(?:style|pace|tempo|rounds?)\b|\bplay(?:s|ed|ing)?\s+slow\b")
SITE = re.compile(r"\b(?:go|goes|going|went|hit|hits|hitting|take|takes|took|taking|plant|plants|planted|planting|"
                  r"attack|attacks|execute|executes|play|plays)\s+(?:on\s+|onto\s+|to\s+)?([ABC])\b(?!['’\-])|"
                  r"\b([ABC])[- ](?:site|hit|execute|take|plant)s?\b")
FK_WEAPON = re.compile(rf"\bopen(?:s|ed|ing)?\s+(?:up\s+|rounds\s+|the round\s+)?with\s+(?:the\s+|an?\s+|their\s+)?{WEAPON}\b|"
                       rf"\bfirst\s+(?:kill|blood|pick)s?\s+(?:\w+\s+){{0,2}}?with\s+(?:the\s+|an?\s+|their\s+)?{WEAPON}\b|"
                       rf"\b{WEAPON}\s+(?:opening\s+(?:kill|pick)s?|first\s+(?:kill|blood|pick)s?)\b|"
                       rf"\b{WEAPON}\s+(?:gets?|got|takes?|took|has|had|makes?|made|finds?|found)\s+"
                       rf"(?:the\s+|most\s+|their\s+|a\s+lot\s+of\s+)?(?:opening\s+(?:kill|pick)s?|first\s+(?:kill|blood|pick)s?)\b")
FIRST_DEATH = (r"\bgive(?:s)?\s+up\s+(?:the\s+)?first\s+(?:kill|blood|pick)s?\b|\bgave\s+up\s+(?:the\s+)?first\b|"
               r"\bdie(?:s)?\s+first\b|\bfirst\s+deaths?\b|\blose(?:s)?\s+(?:the\s+)?opening\s+duels?\b|"
               r"\bfirst\s+to\s+die\b")
FIRST_KILL = r"\bfirst\s+(?:kill|blood|pick)s?\b|\bopening\s+(?:kill|duel|pick)s?\b|\bentry\s+kills?\b"
LOSE_WORD = r"\b(?:lose|loses|lost|losing)\b"
# "win the opening duel" is the first kill itself, not a win claim about the round
WIN_DUEL = r"\b(?:win|wins|won|winning)\s+(?:the\s+|most\s+|their\s+|more\s+|many\s+|a\s+lot\s+of\s+)?(?:\w+\s+)?" \
           r"(?:opening|first|entry)\s+(?:duel|fight|kill|pick)s?\b"
ROLE_COUNT = re.compile(r"\b(zero|no|one|single|two|double|three|triple|[0-3])[- ](duelist|initiator|controller|smoker|"
                        r"sentinel)s?\b|\b(duelist|initiator|controller|smoker|sentinel)[- ]?less\b")
PLAY_WORD = (r"\b(?:play|plays|played|playing|run|runs|ran|running|field|fields|fielded|fielding|pick|picks|picked|"
             r"lock|locks|locked|comps?|composition|lineup|pairing|duo|bring|brings|brought|use|uses|used|main|mains)\b")
HAVE_WEAPON = re.compile(rf"\b(?:have|has|had|having|run|runs|running|ran|buy|buys|bought|buying|use|uses|used|using|"
                         rf"carry|carries|carried|carrying|hold|holds|held|bring|brings|brought|keep|keeps|kept)\s+"
                         rf"(?:an?\s+|the\s+|their\s+|one\s+)?(?:\w+\s+)?{WEAPON}\b")
AGENT_WEAPON = re.compile(r"(?<![\w/])(?:" + "|".join(re.escape(a) for a in _AG) + rf")\s+{WEAPON}\b")
SIDE_WEAPON = re.compile(rf"\b(attack|attacking|defen[cs]e|defensive|defending|t|ct)[- ]side\s+{WEAPON}\b")
WEAPON_MIX = re.compile(rf"\b(?:two|three|four|five|double|triple|[2-5])\s+{WEAPON}\b")
OPP_BUY = [r"\bforc(?:e|es|ed|ing)\s+(?:a\s+|an\s+|the\s+)?(?:[\w-]+\s+){0,3}?(save|eco|force(?:[- ]?buy)?)\b",
           r"\b(save|eco|full[- ]?buy|force(?:[- ]?buy)?)s?\s+from\b(?!\s+(?:them|themselves|they)\b)",
           r"\b(?:against|vs\.?|versus|into)\s+(?:an?\s+|the\s+|their\s+|opponent\s+|enemy\s+)?"
           r"(save|eco|full[- ]?buy|forced buy|force(?:[- ]?buy)?)s?\b"]
OWN_BUY = [(r"\bfull[- ]?(?:buy(?:s|ing)?|bought)\b", ["full"]),
           (r"\bforce(?:[- ]?buy)?(?:s|ing)?\b|\bforced\b|\bforce[- ]?bought\b|\bforcing\b", ["semi-eco", "semi-buy"]),
           (r"\bsav(?:e|es|ed|ing)\b|\becos?\b", ["eco"])]
PLANT = r"\bplant(?:s|ed|ing)?\b|\bspike\s+down\b"
WIN_WORD = r"\b(?:win|wins|won|winning|convert(?:s|ed|ing)?|conversions?|captur(?:e|es|ed|ing)|win[- ]?rate)\b"
TAKE_WORD = (r"\b(?:take|takes|took|taking|secure|secures|secured|securing|claim|claims|claimed|claiming)\s+"
             r"(?:the\s+|a\s+|an\s+|their\s+|its\s+|both\s+|every\s+|most\s+|all\s+)?(?:[\w-]+\s+){0,2}?"
             r"(?:pistols?|rounds?|bonus|anti-ecos?|win|wins|maps?|games?|halves|half)\b")
GAME_WORD = r"\b(?:maps?|games?|series|matches)\b"
ROUND_WORD = r"\brounds?\b"

# ability casts (rules.md sections 2b and 3b)
_SEC = r"\s*(?:s|secs?|seconds)\b"
CAST_FIRST_S = (rf"\b(?:in|within|during)\s+(?:the\s+)?first\s+(\d+){_SEC}|\bwithin\s+(\d+){_SEC}|"
                rf"\bbefore\s+(?:the\s+)?(\d+)\s*(?:s|secs?|seconds|second mark)\b")
CAST_BUY_PHASE = (r"\b(?:in|during)\s+(?:the\s+)?(?:buy(?:ing)?|freeze)[- ]?(?:phase|time)\b|"
                  r"\bbefore\s+(?:the\s+)?barriers?\s+(?:drop|go down|fall)s?\b")
CAST_EARLY = (r"\bearly(?:\s+in\s+(?:the\s+)?rounds?)?\b|\bright away\b|\bstraight away\b|\bimmediately\b|"
              r"\boff the (?:bat|start)\b|\bat the start of (?:the\s+|a\s+)?rounds?\b|\bout of spawn\b")
ULT_WORD = r"\bult(?:s|ed|ing|imates?)?\b"
UTIL_WORD = r"\butil(?:ity|ities|s)?\b|\babilit(?:y|ies)\b"
# where utility went: a site letter or callout after a preposition, or straight after the ability word
LANDING = re.compile(r"(?:\b(?:on|onto|into|at|to|towards?|over|in|through)\s+(?:the\s+)?)(?:[ABC](?![\w'’-])|"
                     r"(?:mid|heaven|hell|main|long|short|link)\b)|(?<=\w)\s+(?:[ABC](?![\w'’-])|mid\b)")


def _buy(word: str) -> list[str]:
    word = word.lower()
    if word.startswith("full"):
        return ["full"]
    if word.startswith("forc"):
        return ["semi-eco", "semi-buy"]
    return ["eco"]


def _weapon(word: str) -> str:
    w = word.lower()
    for cand in (w, w[:-1] if w.endswith("s") else None):
        if cand in vocab.WEAPONS:
            return cand
        if cand in W.WEAPON_WORDS:
            return W.WEAPON_WORDS[cand]
    return w


def _group(m: re.Match) -> str:
    return next(g for g in m.groups() if g)


def X(reason: str, what: str) -> dict:
    return {"observable": False, "reason": reason, "what": what}


def _named_agent(T: "_Text") -> str | None:
    """The agent a clause is about: a capitalised agent name ('their Sova'), or KJ / Brim / KAYO."""
    for m in AGENT.finditer(T.t):
        if T.o[m.start():m.start() + 1].isupper() and T.t[max(0, m.start() - 3):m.start()] != "on ":
            return m.group(1)
    m = re.search(r"\b(" + "|".join(A.AGENT_WORDS) + r")\b", T.t)
    return A.AGENT_WORDS[m.group(1)] if m else None


def _cast(T: "_Text", planted: bool) -> dict | None:
    """An ability-cast measure, a CAN'T OBSERVE reading, or None when the clause names no ability (rules.md 3b)."""
    agent = _named_agent(T)
    known = agent in A.ABILITIES
    ids = None
    for pat, a in A.own_patterns(agent) if known else []:
        if T.take(rf"\b{pat}(?:s|es)?\b"):
            ids = [a]
            break
    for pat, a in A.OWN_NAMES.items() if ids is None else []:
        if T.take(rf"\b(?:{pat})(?:s|es)?\b"):
            if agent and A.OWNER[a] != agent:
                return X(NOT_READ, f"{A.name_words(a)} is not {agent.title()}'s ability")
            ids, agent, known = [a], A.OWNER[a], True
            break
    for pat, kind in A.KIND_WORDS if ids is None else []:
        if T.has(rf"\b(?:{pat})\b"):
            if agent and not known:
                return X(NO_DETECTOR, f"{agent.title()}'s abilities")
            T.take(rf"\b(?:{pat})\b")
            ids = A.of_kind(kind, agent)
            if not ids:
                return X(NOT_READ, f"{agent.title()} has no {kind}")
            break
    if ids is None and T.take(ULT_WORD):
        if not known:
            return X(NO_DETECTOR, "a team's ultimates (six agents' ultimates are never recorded)")
        u = A.ULTIMATE[agent]
        if u in A.NOT_RECORDED:
            return X(NOT_IN_DATA, f"{agent.title()}'s ultimate ({A.name_words(u)} is never recorded)")
        ids = [u]
    if ids is None and T.take(UTIL_WORD):
        if not known:
            return X(NO_DETECTOR, "utility in general (name the ability or the agent)")
        ids = [a for a in A.ABILITIES[agent][:-1] if a not in A.NOT_RECORDED]
    if ids is None:
        return None
    if LANDING.search(T.o):
        return X(NOT_IN_DATA, "where the utility landed (the data has where the caster stood)")
    m = T.take(CAST_FIRST_S)
    if m:
        to_s = int(_group(m))
    elif T.take(CAST_BUY_PHASE):
        to_s = 0
    elif T.take(CAST_EARLY):
        t = load_rules().early_cast_s
        to_s = int(t) if t == int(t) else t
    else:
        to_s = None
    return {"kind": "cast", "abilities": ids, **({"agent": agent} if known else {}),
            **({"to_s": to_s} if to_s is not None else {}), **({"after_plant": True} if planted else {})}


class _Text:
    """A clause in lower case; matched phrases are blanked so later rules do not read them twice."""

    def __init__(self, orig: str, low: str):
        self.o, self.t = orig, low

    def take(self, pat) -> re.Match | None:
        m = re.search(pat, self.t)
        if m:
            self.t = self.t[:m.start()] + " " * (m.end() - m.start()) + self.t[m.end():]
        return m

    def has(self, pat) -> re.Match | None:
        return re.search(pat, self.t)


class _Line:
    """What carries from clause to clause within one line."""

    def __init__(self):
        self.subject: list[str] = []
        self.side: str | None = None
        self.pending: dict | None = None
        self.prev: list[dict] = []
        self.out: list[dict] = []


# ---------------------------------------------------------------- the grammar

class Grammar:
    def __init__(self, known_teams=(), known_players=()):
        self.teams = TeamIndex(list(known_teams) or None)
        reserved = set(ALIASES) | set(vocab.MAPS) | set(vocab.AGENTS) | set(vocab.WEAPONS) | set(W.ROLE_WORDS)
        reserved |= {fold(t) for t in known_teams}
        self.players = PlayerIndex(known_players, reserved)

    # ------------------------------------------------ a whole line

    def line(self, text: str, teams: list[str] | None = None, ctx_map: str | None = None) -> list[dict]:
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            return []
        text = AGENT_AND.sub(r"\1 + ", text)  # "Viper and Omen" is one comp, not two clauses
        text = SITE_PAIR.sub(lambda m: m.group(0).replace(" and ", " + "), text)
        teams = list(teams or [])
        low = text.lower()
        whats = [what for pat, what in W.NOT_IN_DATA_LINE if re.search(pat, low)]
        if whats:
            return [X(NOT_IN_DATA, " and ".join(dict.fromkeys(whats)))]
        mentions = self.teams.find(text)
        doc_team = teams[0] if teams else (mentions[0][3][0] if mentions else None)
        ctx = {"teams": teams or ([doc_team] if doc_team else []), "doc_team": doc_team, "mentions": mentions,
               "recent": bool(W.RECENT.search(low)), "maps": self._maps(text, mentions),
               "the_map": ctx_map if THE_MAP.search(low) else None}
        pool = self._pool(text, low, ctx)
        if pool is not None:
            return [pool]
        ctx["line_side"], low = self._opponent_side(text, low, mentions, ctx)
        st = _Line()
        pos = 0
        for sent in SENTENCE.split(text):
            s0 = text.index(sent, pos)
            pos = s0 + len(sent)
            st.side = None
            who = self.players.opens(sent) or ("a player" if W.PLAYER_PRONOUN.search(sent.lower()) else None)
            if who:
                st.out.append(X(PLAYER, f"{who} (one player, not the team)" if who != "a player" else "one player"))
                continue
            c0 = s0
            for m in [*CLAUSE_BREAK.finditer(sent), None]:
                c1 = s0 + (m.start() if m else len(sent))
                if c1 > c0:
                    self._clause(text[c0:c1], low[c0:c1], c0, st, ctx)
                if m:
                    c0 = s0 + m.end()
        out = st.out
        for r in out:
            if r.get("observable", True) and not r.get("team"):
                r.clear()
                r.update(X(NO_TEAM, "name the team at the start of the line, or in a heading line"))
        uniq = []
        for r in out:
            if r not in uniq:
                uniq.append(r)
        return uniq or [X(NOT_READ, "no claim the grammar can read: try a team, a side or round, and a verb such as "
                                    "win, plant, go B or play")]

    def _pool(self, text: str, low: str, ctx: dict) -> dict | None:
        named_map = False
        for m in MAP.finditer(text):
            if any(start <= m.start() < end for start, end, _, _ in ctx["mentions"]):
                continue
            w, before = m.group(1), low[:m.start()]
            if w.islower() and w in AMBIGUOUS_MAPS and not re.search(r"\b(?:on|in|at|for|like)\s+$", before):
                continue
            named_map = True
            break
        if not MAP_POOL.search(low):
            return X(NO_DETECTOR, "map pool share") if named_map and re.search(r"\bstaple\b", low) else None
        who = self.players.opens(text) or ("a player" if W.PLAYER_PRONOUN.search(low) else None)
        if who:
            return X(PLAYER, f"{who} (one player, not the team)" if who != "a player" else "one player")
        for pat, what in W.NO_DETECTOR:
            if re.search(pat, low):
                return X(NOT_IN_DATA if what in W.NOT_IN_DATA_CLAUSE else NO_DETECTOR, what)
        subjects = self._subject(text, low, _Line(), ctx)
        team = subjects[0] if subjects else None
        teams = {pick(cands, ctx["teams"]) for _, _, _, cands in ctx["mentions"]}
        claims = {claim["op"] for pat, claim, _ in W.pool_claim_words() if pat.search(low)}
        side = any(re.search(rf"\b(?:{pat})\b", low) for pat in W.SIDE_WORDS.values())
        if (named_map or len(teams) > 1 or (team and any(t != team for t in teams)) or BOTH.search(low)
                or POOL_CONDITION.search(low) or side or W.NEGATION.search(low) or re.search(r"\b(?:no|never)\b", low)
                or len(claims) != 1):
            return X(NO_DETECTOR, "map pool share")
        if not team:
            return X(NO_TEAM, "name the team at the start of the line, or in a heading line")
        return self._reading(team, None, {}, None, None, {"kind": "map_pool"}, {"op": claims.pop()}, ctx["recent"])

    def _maps(self, text: str, mentions) -> list[tuple[int, str]]:
        ends = {e for _, e, _, _ in mentions}
        out = []
        for m in MAP.finditer(text):
            w, before = m.group(1), text[:m.start()].lower()
            if re.search(r"\blike\s+$", before):
                continue  # "just like Pearl": a comparison, not the map of the claim
            if w.islower() and w in AMBIGUOUS_MAPS and not re.search(r"\b(?:on|in|at|for)\s+$", before) \
                    and m.start() - 1 not in ends:
                continue
            out.append((m.start(), w.lower()))
        return out

    def _opponent_side(self, text, low, mentions, ctx):
        """'overwhelming G2's defense': the other team's side is named, so the subject played the other one."""
        for s, e, written, cands in mentions:
            m = re.match(r"\s*(attack\w*|offen[cs]\w*|defen[cs]\w*|defend\w*)", low[e:])
            if not m or not re.search(r"['’]s?$", text[s:e]) or _only_lead(text[:s]):
                continue
            if pick(cands, ctx["teams"]) == ctx["doc_team"]:
                continue
            a, b = e + m.start(1), e + m.end(1)
            side = "defense" if m.group(1).startswith(("attack", "offen")) else "attack"
            return side, low[:a] + " " * (b - a) + low[b:]
        return None, low

    # ------------------------------------------------ one clause

    def _clause(self, co: str, c: str, at: int, st: _Line, ctx: dict) -> None:
        if not c.strip(" .!?'\""):
            return
        if SKIP_CLAUSE.match(c):
            return
        for pat, what in W.NO_DETECTOR:
            if re.search(pat, c):
                st.out.append(X(NOT_IN_DATA if what in W.NOT_IN_DATA_CLAUSE else NO_DETECTOR, what))
                st.pending = None
                return
        m = WEAPON_MIX.search(c)
        if m:
            st.out.append(X(NO_DETECTOR, f"weapon mix in a buy ({m.group(0)})"))
            return
        m = SITE_PAIR.search(co)
        if m:
            st.out.append(X(NOT_READ, f"two sites in one claim ({m.group(0)}): check one site per line"))
            st.pending = None
            return
        st.subject = self._subject(co, c, st, ctx)
        f = self._features(co, c)
        if f["cant"]:
            st.out.append(f["cant"])
            st.pending = None
            return
        if f["side"]:
            st.side = f["side"]
        side = f["side"] or ctx["line_side"] or (None if f["number"] else st.side)
        clause_maps = [w for p, w in ctx["maps"] if at <= p < at + len(co)]
        map_ = (clause_maps or [w for _, w in ctx["maps"]] or [ctx["the_map"]])[0]
        round_qual = any(f[k] for k in ("round_type", "after", "buy", "opp_buy", "half", "planted"))
        own_qual = round_qual or f["side"]
        score = f["score"]
        measure, inherited = f["measure"], None
        if measure is None:
            if score and side:
                measure = WIN
            elif score and map_:
                measure = MAP_WIN
            elif f["win"]:
                measure = MAP_WIN if f["game_word"] and not own_qual and not f["round_word"] else WIN
            elif (f["number"] or f["quant"] or f["strength"] or f["neg"]) and own_qual:
                measure = WIN
            elif f["strength"] and map_ and not own_qual and not f["round_word"]:
                measure = MAP_WIN
            elif round_qual and st.prev and st.prev[0]["unit"] == "round":
                measure, inherited = st.prev[0]["measure"], st.prev[0]["claim"]
            elif f["number"] and not own_qual and st.prev:
                for r in st.prev:  # "its third of four attempts": the number belongs to the claim before
                    r["claim"] = f["number"]
                return
            else:
                st.pending = f["quant"] or f["strength"] or f["neg"] or f["number"] or st.pending
                return
        if score and not ((measure is WIN and side) or measure is MAP_WIN):
            score = None
        claim = f["number"] or score or f["quant"] or f["strength"] or f["neg"] or st.pending or inherited or USUALLY
        st.pending = None
        if measure["kind"] in ("site", "plant_time"):
            side = side or "attack"
        opps = [pick(cands, ctx["teams"]) for _, _, _, cands in ctx["mentions"]]
        made = []
        for team in st.subject or [None]:
            opp = next((o for o in opps if o not in st.subject), None)
            made.append(self._reading(team, opp, f, side, map_, measure, claim, ctx["recent"]))
        st.out.extend(made)
        st.prev = made

    def _subject(self, co: str, c: str, st: _Line, ctx: dict) -> list[str]:
        if BOTH.search(c) and len(ctx["teams"]) >= 2:
            return list(ctx["teams"])
        found = self.teams.find(co)
        if found and _only_lead(co[:found[0][0]]):
            return [pick(found[0][3], ctx["teams"])]
        return st.subject or ([ctx["doc_team"]] if ctx["doc_team"] else [])

    def _features(self, co: str, c: str) -> dict:
        T = _Text(co, c)
        f = dict.fromkeys(("side", "half", "round_type", "after", "buy", "opp_buy", "planted", "measure", "number",
                           "quant", "strength", "neg", "score", "win", "game_word", "round_word", "cant"))
        for pat, after in AFTER:
            m = T.take(pat)
            if m:
                f["after"] = after
                if after in PISTOL_AFTER:
                    f["round_type"] = "post-pistol"
                half = next((g for g in m.groups() if g), None) if m.re.groups else None
                if half:
                    f["half"] = 1 if half == "first" else 2
                break
        # rules.md section 2: a bonus round only follows a won pistol and a won post-pistol round, so "after a lost
        # pistol ... bonus round" names a round the rules don't have
        if f["after"] == "pistol_loss" and T.has(r"\bbonus(?:es)?\b"):
            f["cant"] = X(NOT_READ, "a bonus round after a lost pistol (the bonus follows a pistol win)")
            return f
        # not read yet (tasks/parser-lose-opening-duel-and-agent-first-kill.md): a card on another count is worse
        # than none, so these say so until the parser reads them
        duel = T.has(FIRST_KILL) or T.has(FIRST_DEATH)
        if duel and re.search(WIN_WORD, re.sub(WIN_DUEL, " ", T.t)):
            f["cant"] = X(NOT_READ, "a win claim about the rounds after the opening duel")
            return f
        if T.has(LOSE_WORD) and not T.has(FIRST_DEATH):
            f["cant"] = X(NOT_READ, 'a "lose" claim (say it as a win claim, for example "win at most half")')
            return f
        if duel and not FK_WEAPON.search(T.t) and _named_agent(T):
            f["cant"] = X(NOT_READ, "one agent's first kills (the team's first kills are read)")
            return f
        if T.take(r"\bretak(?:e|es|ing)\b"):
            f.update(side="defense", planted=True)
        if T.take(r"\bpost[- ]?plants?\b|\b(?:after|once)\s+(?:the\s+|a\s+|their\s+)?(?:plant|planting|spike\s+"
                  r"(?:is\s+|goes\s+)?(?:down|planted))\b|\bafter\s+(?:they\s+)?plant(?:ing)?\b"):
            f.update(side="attack", planted=True)
        if f["round_type"] is None:
            if T.take(r"\banti[- ]?ecos?\b"):
                f.update(round_type="post-pistol", after="pistol_win")
            elif T.take(r"\bbonus(?:es)?\b"):
                f.update(round_type="bonus", after="pistol_and_post_pistol_win")
            elif T.take(r"\b(?:round\s+(?:three|3)|third\s+round|3rd\s+round)\b"):
                f["round_type"] = "bonus"
            elif T.take(r"\b(?:round\s+(?:two|2)|second\s+round|2nd\s+round)\b"):
                f["round_type"] = "post-pistol"
            elif T.take(r"\b(?:the\s+)?(?:following|next)\s+(?:\w+\s+)?rounds?\b"):
                if f["after"] is None:  # "after a round loss they force the next round" is that same round
                    f.update(round_type="post-pistol", after="pistol_win")
            elif T.take(r"\bovertime\b"):
                f["round_type"] = "overtime"
        m = T.take(r"\b(first|second|1st|2nd)(?=[- ]+(?:half|halves|pistol))")
        if m:
            f["half"] = 1 if m.group(1) in ("first", "1st") else 2
        if f["round_type"] is None and T.has(r"\bpistols?\b"):
            f["round_type"] = "pistol"
        # measures, most specific first
        cast = _cast(T, bool(f["planted"]))
        if cast and cast.get("observable") is False:
            f["cant"] = cast
            return f
        sw = SIDE_WEAPON.search(T.t)
        held = sw or HAVE_WEAPON.search(T.t) or AGENT_WEAPON.search(T.t)
        if cast:
            f["measure"] = cast
        elif T.take(THRIFTY):  # rules.md section 2: won on eco or semi-eco against a full buy
            f.update(measure=WIN, buy=["eco", "semi-eco"], opp_buy=["full"])
        elif T.take(PLANT_FAST):
            f["measure"] = {"kind": "plant_time", "window": "fast"}
        elif T.take(PLANT_LATE):
            f["measure"] = {"kind": "plant_time", "window": "late"}
        elif SITE.search(co):
            f["measure"] = {"kind": "site", "site": _group(SITE.search(co))}
        elif FK_WEAPON.search(T.t):
            f["measure"] = {"kind": "fk_weapon", "weapon": _weapon(_group(FK_WEAPON.search(T.t)))}
        elif T.take(FIRST_DEATH):
            f["measure"] = {"kind": "first_death"}
        elif T.take(FIRST_KILL):
            f["measure"] = {"kind": "first_kill"}
        elif ROLE_COUNT.search(T.t):
            m = ROLE_COUNT.search(T.t)
            role = W.ROLE_WORDS[m.group(2) or m.group(3)]
            lo, hi = W.ROLE_COUNT[m.group(1)] if m.group(1) else (None, 0)
            f["measure"] = {"kind": "role_count", "role": role, **({"min": lo} if lo is not None else {}),
                            **({"max": hi} if hi is not None else {})}
        elif held and _named_agent(T):  # "their Jett holds the Op": that agent's weapon, not the comp
            if sw:
                f["side"] = "attack" if sw.group(1).startswith(("att", "t")) and sw.group(1) != "ct" else "defense"
            f["measure"] = {"kind": "has_weapon", "weapon": _weapon(_group(held) if not sw else sw.group(2)),
                            "agent": _named_agent(T)}
        elif self._agents(co, T.t):
            f["measure"] = {"kind": "agents", "all": self._agents(co, T.t)}
        elif sw:
            f["side"] = "attack" if sw.group(1).startswith(("att", "t")) and sw.group(1) != "ct" else "defense"
            f["measure"] = {"kind": "has_weapon", "weapon": _weapon(sw.group(2))}
        elif HAVE_WEAPON.search(T.t):
            f["measure"] = {"kind": "has_weapon", "weapon": _weapon(HAVE_WEAPON.search(T.t).group(1))}
        win = T.has(WIN_WORD) or T.has(TAKE_WORD)
        if f["measure"] is None or f["measure"]["kind"] == "cast":
            qual = win or f["measure"]  # "on eco rounds" narrows the rounds of a cast claim
            opp = next((m for m in (T.take(p) for p in OPP_BUY) if m), None)
            own = next(((m, b) for m, b in ((T.take(p), b) for p, b in OWN_BUY) if m), None)
            if opp:
                if qual:
                    f["opp_buy"] = _buy(opp.group(1))
                else:
                    f["measure"] = {"kind": "opp_buy", "buy": _buy(opp.group(1))}
            elif own:
                if qual:
                    f["buy"] = own[1]
                else:
                    f["measure"] = {"kind": "buy", "buy": own[1]}
        if f["measure"] is None and T.take(PLANT):
            f["measure"] = {"kind": "plant"}
        for side, pat in W.SIDE_WORDS.items():
            if f["side"] is None and T.has(rf"\b(?:{pat})\b"):
                f["side"] = side
        f["win"] = bool(win)
        f["game_word"] = bool(T.has(GAME_WORD))
        f["round_word"] = bool(T.has(ROUND_WORD))
        # how much
        for pat, claim, _ in W.claim_words():
            if pat.search(T.t):
                key = "strength" if claim["op"].endswith("_league") else "quant"
                f[key] = f[key] or claim
                if key == "strength":  # "less often than other teams" is not also "often"
                    T.take(pat)
        if W.NEGATION.search(T.t):
            f["neg"] = NEGATED
        m = W.PERCENT.search(T.t)
        if m:
            f["number"] = _about(float(m.group(1)) / 100)
        else:
            m = W.X_OF_Y.search(T.t) or W.SLASH.search(T.t)
            if m and 0 < W.number(m.group(1)) <= W.number(m.group(2)):
                f["number"] = _about(W.number(m.group(1)) / W.number(m.group(2)))
        m = W.SCORE.search(T.t)
        if m and int(m.group(1)) + int(m.group(2)) > 0:
            f["score"] = _about(int(m.group(1)) / (int(m.group(1)) + int(m.group(2))))
        return f

    def _agents(self, co: str, t: str) -> list[str]:
        if not re.search(PLAY_WORD, t):
            return []
        out = []
        for m in AGENT.finditer(t):
            if not co[m.start():m.start() + 1].isupper() or t[max(0, m.start() - 3):m.start()] == "on ":
                continue  # lower case is an ordinary word; "Asuna on Neon" names a player's agent
            if m.group(1) not in out:
                out.append(m.group(1))
        return out

    @staticmethod
    def _reading(team, opp, f, side, map_, measure, claim, recent) -> dict:
        unit = "pool" if measure["kind"] == "map_pool" else "map" if measure["kind"] in vocab.MAP_MEASURES else "round"
        r = {"observable": True, "team": team, "opponent": opp, "side": None, "map": map_, "half": None,
             "round_type": None, "after": None, "buy": None, "opp_buy": None, "planted": None,
             "recent": True if recent else None, "unit": unit, "measure": dict(measure), "claim": dict(claim)}
        if unit == "round":
            r.update(side=side, half=f["half"], round_type=f["round_type"], after=f["after"], buy=f["buy"],
                     opp_buy=f["opp_buy"],
                     planted=True if f["planted"] or measure["kind"] in ("site", "plant_time") else None)
        return r

    # ------------------------------------------------ a document

    def heading(self, line: str):
        """(teams, map) when a line only names a team and/or a map ('Cloud9', '## Bind', 'Cloud9 vs G2 - Haven')."""
        s = line.strip().lstrip("#").strip().rstrip(":").strip()
        if not s or len(s.split()) > 6:
            return None
        found = self.teams.find(s)
        maps = [w.lower() for w in MAP.findall(s)]
        rest = fold(s)
        for st, e, _, _ in sorted(found, reverse=True):
            rest = rest[:st] + " " + rest[e:]
        rest = MAP.sub(" ", rest)
        rest = re.sub(r"\b(?:vs|versus|v|map|maps|on|the|scouting|notes|report|and|game|series)\b|[-–—|/&.:#()]", " ",
                      rest)
        if re.search(r"\w", rest) or not (found or maps):
            return None
        return [c[0] for _, _, _, c in found], (maps[0] if maps else None)


def _only_lead(prefix: str) -> bool:
    return all(w in LEAD for w in re.findall(r"[a-z']+", fold(prefix)))


def _about(v: float) -> dict:
    return {"op": "about", "value": round(v, 4)}


@lru_cache(maxsize=4)
def grammar(known_teams: tuple = (), known_players: tuple = ()) -> Grammar:
    return Grammar(known_teams, known_players)


def parse_line(text: str, teams=None, map=None, known_teams=None, known_players=None) -> list[dict]:  # noqa: A002
    """Readings for one line. `teams` are the teams the document is about (first = the subject by default)."""
    return grammar(tuple(known_teams or ()), tuple(known_players or ())).line(text, teams, map)


BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")


def parse_doc(text: str, known_teams=None, known_players=None) -> list[dict]:
    """[{"line", "readings", "team"}] for every claim line. A heading line naming a team or map sets who and where the
    following lines are about; with no team heading, the first team the document names is the subject ("team")."""
    g = grammar(tuple(known_teams or ()), tuple(known_players or ()))
    lines = [BULLET.sub("", ln).strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    heads = [g.heading(ln) for ln in lines]
    first = next((t for h in heads if h for t in h[0]), None)
    if first is None:
        first = next((m[3][0] for ln in lines for m in g.teams.find(ln)), None)
    doc_teams, section_map, out = ([first] if first else []), None, []
    for ln, h in zip(lines, heads):
        if h is not None:
            if h[0]:
                doc_teams, section_map = h[0], h[1]
            elif h[1]:
                section_map = h[1]
            continue
        out.append({"line": ln, "readings": g.line(ln, doc_teams, section_map),
                    "team": doc_teams[0] if doc_teams else None})
    return out
