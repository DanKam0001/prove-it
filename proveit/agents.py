"""Agent roles, keyed by the character id GRID puts in the full state (`players[].character.id`)."""
from __future__ import annotations

ROLES: dict[str, str] = {
    "jett": "duelist", "neon": "duelist", "phoenix": "duelist", "raze": "duelist", "reyna": "duelist",
    "yoru": "duelist", "iso": "duelist", "waylay": "duelist",
    "breach": "initiator", "fade": "initiator", "gekko": "initiator", "kay/o": "initiator", "skye": "initiator",
    "sova": "initiator", "tejo": "initiator",
    "astra": "controller", "brimstone": "controller", "clove": "controller", "harbor": "controller",
    "omen": "controller", "viper": "controller",
    "chamber": "sentinel", "cypher": "sentinel", "deadlock": "sentinel", "killjoy": "sentinel", "sage": "sentinel",
    "vyse": "sentinel", "veto": "sentinel",
}

ROLE_NAMES = ("duelist", "initiator", "controller", "sentinel")


def role_of(agent: str | None) -> str | None:
    return ROLES.get((agent or "").lower())
