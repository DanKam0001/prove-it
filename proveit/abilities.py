"""Agent abilities as the cast supplement names them (`casts.ability`), and the words a scouting line uses for them.

Every id below was checked against the store: each is cast only by its own agent (FIELDS.md, "Ability casts"). Six
ultimates and Reyna's Dismiss never appear in the supplement (NOT_RECORDED), so a claim about one of them, or about a
team's ultimates in general, cannot be counted.
"""
from __future__ import annotations

import re

# agent -> its abilities, the ultimate last
ABILITIES: dict[str, tuple[str, ...]] = {
    "astra": ("gravity-well", "nova-pulse", "nebula-dissipate", "stars", "cosmic-divide"),
    "breach": ("aftershock", "flashpoint", "fault-line", "rolling-thunder"),
    "brimstone": ("stim-beacon", "incendiary", "sky-smoke", "orbital-strike"),
    "chamber": ("trademark", "headhunter", "rendezvous", "tour-de-force"),
    "clove": ("pick-me-up", "meddle", "ruse", "not-dead-yet"),
    "cypher": ("trapwire", "cyber-cage", "spycam", "neural-theft"),
    "deadlock": ("gravnet", "sonic-sensor", "barrier-mesh", "annihilation"),
    "fade": ("prowler", "seize", "haunt", "nightfall"),
    "gekko": ("mosh-pit", "wingman", "dizzy", "thrash"),
    "harbor": ("cascade", "storm-surge", "cove", "high-tide", "reckoning"),  # cascade and storm-surge share a slot
    "iso": ("contingency", "undercut", "double-tap", "kill-contract"),
    "jett": ("cloudburst", "updraft", "tailwind", "blade-storm"),
    "kay/o": ("frag-ment", "flash-drive", "zero-point", "null-cmd"),
    "killjoy": ("nanoswarm", "alarmbot", "turret", "lockdown"),
    "miks": ("m-pulse", "harmonize", "waveform", "bassquake"),
    "neon": ("fast-lane", "relay-bolt", "high-gear", "overdrive"),
    "omen": ("shrouded-step", "paranoia", "dark-cover", "from-the-shadows"),
    "phoenix": ("blaze", "curveball", "hot-hands", "run-it-back"),
    "raze": ("boom-bot", "blast-pack", "paint-shells", "showstopper"),
    "reyna": ("leer", "devour", "dismiss", "empress"),
    "sage": ("barrier-orb", "slow-orb", "healing-orb", "resurrection"),
    "skye": ("regrowth", "trailblazer", "guiding-light", "seekers"),
    "sova": ("owl-drone", "shock-bolt", "recon-bolt", "hunter's-fury"),
    "tejo": ("stealth-drone", "special-delivery", "guided-salvo", "armageddon"),
    "veto": ("crosscut", "chokehold", "interceptor", "evolution"),
    "viper": ("snake-bite", "poison-cloud", "toxic-screen", "viper's-pit"),
    "vyse": ("razorvine", "shear", "arc-rose", "steel-garden"),
    "waylay": ("saturate", "light-speed", "refract", "convergent-paths"),
    "yoru": ("fakeout", "blindside", "gatecrash", "dimensional-drift"),
}
ULTIMATE = {agent: ids[-1] for agent, ids in ABILITIES.items()}
OWNER = {a: agent for agent, ids in ABILITIES.items() for a in ids}
# Never cast in any supplement file (checked over all 1,516,833 rows): GRID does not report them.
NOT_RECORDED = frozenset({"blade-storm", "run-it-back", "empress", "overdrive", "cosmic-divide", "evolution", "dismiss"})

# What a coach calls an ability: the kind word, then the abilities of that kind.
KINDS: dict[str, tuple[str, ...]] = {
    "smoke": ("dark-cover", "sky-smoke", "nebula-dissipate", "cloudburst", "poison-cloud", "ruse", "cove"),
    "flash": ("flashpoint", "curveball", "leer", "guiding-light", "flash-drive", "paranoia", "blindside", "arc-rose",
              "dizzy"),
    "molly": ("snake-bite", "nanoswarm", "incendiary", "hot-hands", "mosh-pit", "frag-ment"),
    "wall": ("toxic-screen", "barrier-orb", "high-tide", "fast-lane", "blaze", "barrier-mesh", "shear"),
    "trap": ("trapwire", "alarmbot", "trademark", "sonic-sensor"),
    "drone": ("owl-drone", "stealth-drone"),
    "dog": ("prowler", "trailblazer"),
    "stun": ("fault-line", "nova-pulse", "relay-bolt", "special-delivery"),
    "heal": ("healing-orb", "regrowth"),
    "recon": ("recon-bolt", "haunt"),
    "teleport": ("shrouded-step", "gatecrash", "rendezvous"),
    "dash": ("tailwind", "light-speed"),
}
KIND_WORDS = [  # (pattern on the lower-case clause, kind)
    (r"smok(?:e|es|ed|ing)", "smoke"),
    (r"(?:pop[- ]?)?flash(?:es|ed|ing)?|blinds", "flash"),
    (r"moll(?:y|ies|ied)|incendiar(?:y|ies)", "molly"),
    (r"wall(?:s|ed|ing)?", "wall"),
    (r"trap(?:s|ped|ping)?|trip(?:s|wires?)", "trap"),
    (r"dron(?:e|es|ed|ing)", "drone"),
    (r"dogs?", "dog"),
    (r"stun(?:s|ned|ning)?|concuss(?:es|ed|ion|ions)?", "stun"),
    (r"heal(?:s|ed|ing)?", "heal"),
    (r"recon(?:s|ned|ning)?|darts?|arrows?|scan(?:s|ned|ning)?", "recon"),
    (r"teleport(?:s|ed|ing)?|tp(?:s|ed|ing)?", "teleport"),
    (r"dash(?:es|ed|ing)?", "dash"),
]
# Ability names that are ordinary words count only when their agent is named in the same clause ("Fade haunts").
# These do not need the agent: no scouting line uses them for anything else.
OWN_NAMES = {"recon bolt": "recon-bolt", "shock dart": "shock-bolt", "shock bolt": "shock-bolt",
             "owl drone": "owl-drone", "boom ?bot": "boom-bot", "satchel": "blast-pack", "blast ?pack": "blast-pack",
             "spy ?cam|camera|cam": "spycam", "cyber ?cage|cage": "cyber-cage", "trap ?wire": "trapwire",
             "alarm ?bot": "alarmbot", "nano ?swarm": "nanoswarm", "turret": "turret", "sky ?smoke": "sky-smoke",
             "stim ?beacon": "stim-beacon", "toxic screen": "toxic-screen", "snake ?bite": "snake-bite",
             "poison cloud|viper orb": "poison-cloud", "slow ?orb": "slow-orb", "barrier ?orb": "barrier-orb",
             "healing orb": "healing-orb", "fault ?line": "fault-line", "flash ?point": "flashpoint",
             "updraft": "updraft", "tail ?wind": "tailwind", "cloud ?burst": "cloudburst", "paint shells": "paint-shells",
             "frag-?ment": "frag-ment", "flash ?drive": "flash-drive", "zero ?point": "zero-point",
             "gravity well": "gravity-well", "nova pulse": "nova-pulse", "high tide": "high-tide",
             "barrier mesh": "barrier-mesh", "grav ?net": "gravnet", "sonic sensor": "sonic-sensor",
             "mosh ?pit": "mosh-pit", "dark cover": "dark-cover", "shrouded step": "shrouded-step",
             "razorvine": "razorvine", "arc rose": "arc-rose", "stealth drone": "stealth-drone"}
AGENT_WORDS = {"kj": "killjoy", "brim": "brimstone", "kayo": "kay/o"}


def name_words(ability: str) -> str:
    """'recon-bolt' -> 'Recon Bolt'."""
    return " ".join(w[:1].upper() + w[1:] for w in ability.replace("-", " ").split())


def own_patterns(agent: str) -> list[tuple[str, str]]:
    """(pattern, ability) for the names of the agent's abilities ('dark cover', 'dark-cover'), longest first."""
    pats = [(re.escape(a).replace(r"\-", r"[- ]?"), a) for a in ABILITIES[agent]]
    return sorted(pats, key=lambda p: -len(p[0]))


def of_kind(kind: str, agent: str | None = None) -> list[str]:
    return [a for a in KINDS[kind] if agent is None or OWNER[a] == agent]


def words(abilities: list[str]) -> str:
    """How a card names a set of abilities: 'a smoke' for a whole kind, else the ability names."""
    kind = next((k for k, ids in KINDS.items() if sorted(ids) == sorted(abilities)), None)
    if kind:
        return f"{'an' if kind[0] in 'aeiou' else 'a'} {kind}"
    return " / ".join(name_words(a) for a in abilities)
