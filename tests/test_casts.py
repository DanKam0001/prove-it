"""Placing made-up ability casts in made-up rounds (no GRID data), and how a card words a cast claim."""
from datetime import datetime, timezone

from proveit import abilities, describe
from proveit.store.casts import place

# game g: round 1's buy phase starts at 1000 s, barriers drop at 1030, won at 1100; round 2: 1105, 1135, 1200.
ROUNDS = {"g": [(1000.0, 1030.0, 1100.0, 1, "1", "2"), (1105.0, 1135.0, 1200.0, 2, "2", "1")]}
PLAYERS = {("g", 1, "p1"): ("1", "sova"), ("g", 2, "p1"): ("1", "sova")}
HAVEN_B = {"x": 1885, "y": -9231}


def cast(t, game="g", player="p1", **kw):
    at = datetime.fromtimestamp(t, timezone.utc).isoformat().replace("+00:00", "Z")
    return {"game_id": game, "occurred_at": at, "player_id": player, "ability": "recon-bolt", "slot": "ability_2",
            "in_grid": True, "quality": "interpolated", "interpolated": {"position": HAVEN_B}, **kw}


def test_a_cast_belongs_to_the_round_whose_buy_phase_began_last():
    rows, why = place("s", [cast(1010), cast(1050), cast(1140)], ROUNDS, PLAYERS, {"g": "haven"})
    assert [(r[2], r[3], r[5], r[6]) for r in rows] == [(1, -20.0, "1", "attack"), (1, 20.0, "1", "attack"),
                                                         (2, 5.0, "1", "defense")]
    assert {r[12] for r in rows} == {"B"} and why["kept"] == 3


def test_casts_outside_a_round_are_left_out_and_counted():
    _, why = place("s", [cast(990), cast(1102), cast(1050, game="zz"), cast(1050, player="p9")],
                   ROUNDS, PLAYERS, {"g": "haven"})
    assert dict(why) == {"before the map's first round": 1, "after the round was won": 1,
                         "game not in the store": 1, "caster or barrier time missing": 1}


def test_a_gap_uses_the_nearer_frame():
    far, near = {"offset_ms": -900, "position": {"x": 0, "y": 0}}, {"offset_ms": 300, "position": HAVEN_B}
    rows, _ = place("s", [cast(1050, quality="gap_exceeded", frame_before=far, frame_after=near)],
                    ROUNDS, PLAYERS, {"g": "haven"})
    assert (rows[0][10], rows[0][11]) == (1885, -9231)


def test_cards_name_the_ability_or_the_kind():
    m = {"kind": "cast", "abilities": ["recon-bolt"], "agent": "sova", "to_s": 20}
    assert describe.event(m) == "their Sova used Recon Bolt in the first 20 s"
    assert describe.event({"kind": "cast", "abilities": list(abilities.KINDS["smoke"]), "to_s": 0}) == \
        "used a smoke in the buy phase"
    assert describe.event({"kind": "cast", "abilities": ["snake-bite"], "after_plant": True}) == \
        "used Snake Bite after the plant"


def test_never_recorded_abilities_are_not_offered():
    from proveit.vocab import ABILITY_IDS
    assert abilities.NOT_RECORDED.isdisjoint(ABILITY_IDS)
    assert all(abilities.ULTIMATE[a] == ids[-1] for a, ids in abilities.ABILITIES.items())
