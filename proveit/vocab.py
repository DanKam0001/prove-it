"""The values every reading field can take. The parser, the chip editor and the MCP list_fields tool all read this."""
from __future__ import annotations

from .abilities import ABILITIES, KINDS, NOT_RECORDED
from .agents import ROLE_NAMES, ROLES
from .rules import load_rules
from .sites import maps_sites

MAPS = tuple(sorted(maps_sites()))
SITES = maps_sites()
SIDES = ("attack", "defense")
ROUND_TYPES = ("pistol", "post-pistol", "bonus", "regular", "overtime")
BUYS = ("pistol", "eco", "semi-eco", "semi-buy", "full")
AFTER = ("pistol_win", "pistol_loss", "pistol_and_post_pistol_win", "round_win", "round_loss", "eco")
PLANT_WINDOWS = ("fast", "mid", "late")
WEAPONS = ("ares", "bandit", "bucky", "bulldog", "classic", "frenzy", "ghost", "guardian", "judge", "marshal",
           "melee", "odin", "operator", "outlaw", "phantom", "sheriff", "shorty", "spectre", "stinger", "vandal")
AGENTS = tuple(sorted(set(ROLES) | {"miks"}))
ABILITY_IDS = sorted(a for ids in ABILITIES.values() for a in ids if a not in NOT_RECORDED)
ROLES_ = ROLE_NAMES
OPS = ("at_least", "at_most", "about", "above_league", "below_league")
MEASURES = {
    "win": "the team won the round",
    "map_win": "the team won the map",
    "map_pool": "the team won more maps than it lost on that map in the league",
    "plant": "the spike was planted",
    "site": "the plant was at the site",
    "first_kill": "the team got the first kill",
    "first_death": "the opponent got the first kill",
    "fk_weapon": "the team's first kill was with the weapon",
    "has_weapon": "a player on the team (the named agent, if any) held the weapon when the buy phase ended",
    "cast": "a player on the team used one of the abilities (before to_s seconds; after the plant if after_plant)",
    "plant_time": "the plant came in the time window",
    "buy": "the team's buy type",
    "opp_buy": "the opponent's buy type",
    "agents": "every named agent was in the team's five",
    "role_count": "the team's five had that many agents of the role",
}
MAP_MEASURES = ("map_win", "agents", "role_count")


def quantifiers() -> dict[str, float]:
    return dict(load_rules().quantifiers)


def field_list() -> dict:
    """What a model (or a person) may see about the data: field names and allowed values, never rows."""
    return {
        "reading": {
            "team": "a team name as it appears in the data",
            "opponent": "a team name, or empty for every opponent",
            "side": list(SIDES), "map": list(MAPS), "half": [1, 2], "round_type": list(ROUND_TYPES),
            "after": list(AFTER), "buy": list(BUYS), "opp_buy": list(BUYS), "planted": [True, False],
            "recent": "true = only the team's last recent_days days", "unit": ["round", "map", "pool"],
        },
        "measure": {"kind": MEASURES, "site": SITES, "weapon": list(WEAPONS), "window": list(PLANT_WINDOWS),
                    "buy": list(BUYS), "all": list(AGENTS), "role": list(ROLES_), "min/max": "0-5",
                    "agent": list(AGENTS), "abilities": ABILITY_IDS, "ability_kinds": dict(KINDS),
                    "to_s": "seconds after the barriers dropped (the buy phase is negative)", "after_plant": [True]},
        "claim": {"op": list(OPS), "q": quantifiers(), "value": "a rate between 0 and 1 (for op=about)"},
        "unobservable": {"reason": ["not in the data", "in the data, no detector yet", "about a player"]},
    }
