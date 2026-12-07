"""The parser on made-up lines and made-up team names (no GRID data)."""
import pytest

from proveit.parse import parse_doc, parse_line
from proveit.parse.words import claim_words

TEAMS = ("Alpha", "Bravo", "Charlie", "Delta", "Echo")
PLAYERS = ("Zephyrine", "Quillon")


def read(line, teams=("Alpha",), map=None):  # noqa: A002
    out = parse_line(line, teams=list(teams), map=map, known_teams=TEAMS, known_players=PLAYERS)
    return [{k: v for k, v in r.items() if v not in (None, False)} for r in out]


def one(line, **kw):
    rs = read(line, **kw)
    assert len(rs) == 1, rs
    return rs[0]


def test_quantifier_words_come_from_the_rules():
    words = {w for _, _, w in claim_words()}
    assert {"always", "usually", "rarely", "never", "strong", "struggles"} <= words


def test_same_paste_same_chips():
    doc = "# Bravo\n- They go A on Bind.\n- Alpha never save after losing the pistol.\n"
    assert parse_doc(doc, known_teams=TEAMS) == parse_doc(doc, known_teams=TEAMS)


def test_site_after_a_pistol_win():
    r = one("Alpha go B after winning the pistol on attack.")
    assert r["measure"] == {"kind": "site", "site": "B"}
    assert (r["side"], r["round_type"], r["after"], r["planted"]) == ("attack", "post-pistol", "pistol_win", True)
    assert r["claim"] == {"op": "at_least", "q": "usually"}


@pytest.mark.parametrize("line, value", [("Alpha win 60% of their pistol rounds.", 0.6),
                                         ("Alpha won 7 of their last 10 pistols.", 0.7)])
def test_a_number_is_an_about_claim(line, value):
    r = one(line)
    assert (r["round_type"], r["measure"], r["claim"]) == ("pistol", {"kind": "win"}, {"op": "about", "value": value})


def test_opening_weapon_and_side():
    r = one("Alpha always open with the Operator on defense.")
    assert (r["side"], r["measure"], r["claim"]) == ("defense", {"kind": "fk_weapon", "weapon": "operator"},
                                                     {"op": "at_least", "q": "always"})


def test_strength_on_a_map_is_a_map_win_against_the_league():
    r = one("Alpha are strong on Haven.")
    assert (r["unit"], r["map"], r["measure"], r["claim"]) == ("map", "haven", {"kind": "map_win"},
                                                               {"op": "above_league"})


def test_plant_time_implies_attack():
    r = one("Bravo rarely plant fast.")
    assert (r["team"], r["side"], r["measure"], r["claim"]) == ("Bravo", "attack",
                                                                {"kind": "plant_time", "window": "fast"},
                                                                {"op": "at_most", "q": "rarely"})


def test_two_agents_joined_by_and_are_one_comp():
    r = one("Alpha play Viper and Omen on Lotus.")
    assert (r["unit"], r["map"], r["measure"]) == ("map", "lotus", {"kind": "agents", "all": ["viper", "omen"]})


def test_role_count():
    assert one("Alpha run double controller.")["measure"] == {"kind": "role_count", "role": "controller", "min": 2}


@pytest.mark.parametrize("line, buy", [("Alpha force after losing the pistol.", ["semi-eco", "semi-buy"]),
                                       ("Alpha never save after losing the pistol.", ["eco"])])
def test_own_buy_after_a_pistol_loss(line, buy):
    r = one(line)
    assert (r["after"], r["measure"]) == ("pistol_loss", {"kind": "buy", "buy": buy})


def test_recent_and_anti_eco():
    r = one("Alpha win most anti-eco rounds lately.")
    assert (r["round_type"], r["after"], r["recent"]) == ("post-pistol", "pistol_win", True)


def test_bonus_round():
    r = one("Charlie win the bonus round.")
    assert (r["team"], r["round_type"], r["after"]) == ("Charlie", "bonus", "pistol_and_post_pistol_win")


def test_opponent_and_weakness():
    r = one("Bravo's defense is weak against Alpha.")
    assert (r["team"], r["opponent"], r["side"], r["claim"]) == ("Bravo", "Alpha", "defense", {"op": "below_league"})


@pytest.mark.parametrize("line, reason", [
    ("Their fakes on Split are good.", "not in the data"),
    ("Alpha lurk a lot", "in the data, no detector yet"),
    ("Zephyrine always takes the first duel.", "about a player"),
    ("he is the best player on the team", "about a player"),
    ("they are good", "not read"),
])
def test_what_cannot_be_counted_says_why(line, reason):
    r = one(line)
    assert r["reason"] == reason and r["what"]


def test_headings_set_the_team_and_the_map():
    doc = "# Bravo\n- They go A on Bind.\nCharlie vs Delta - Ascent\n- Charlie win the map often.\n"
    got = [(it["line"], it["readings"][0]) for it in parse_doc(doc, known_teams=TEAMS)]
    assert [ln for ln, _ in got] == ["They go A on Bind.", "Charlie win the map often."]
    assert (got[0][1]["team"], got[0][1]["map"]) == ("Bravo", "bind")
    assert (got[1][1]["team"], got[1][1]["map"], got[1][1]["measure"]) == ("Charlie", "ascent", {"kind": "map_win"})
