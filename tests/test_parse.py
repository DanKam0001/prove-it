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


@pytest.mark.parametrize("line, after, measure", [
    ("Alpha force after losing a round.", "round_loss", {"kind": "buy", "buy": ["semi-eco", "semi-buy"]}),
    ("After a lost round Alpha usually save.", "round_loss", {"kind": "buy", "buy": ["eco"]}),
    ("Alpha full buy after winning a round.", "round_win", {"kind": "buy", "buy": ["full"]}),
    ("Alpha always full buy after an eco.", "eco", {"kind": "buy", "buy": ["full"]}),
    ("After a round loss Alpha rarely win the next round.", "round_loss", {"kind": "win"}),
])
def test_after_the_previous_round(line, after, measure):
    r = one(line)
    assert (r["after"], r["measure"], r.get("round_type")) == (after, measure, None)


def test_a_map_loss_is_not_a_round_loss():
    assert "after" not in one("Alpha win the pistol after the loss of their first map.")


def test_thrifty_is_a_win_on_a_light_buy_against_a_full_buy():
    r = one("Alpha get a lot of thrifties.")
    assert (r["measure"], r["buy"], r["opp_buy"]) == ({"kind": "win"}, ["eco", "semi-eco"], ["full"])


def test_recent_and_anti_eco():
    r = one("Alpha win most anti-eco rounds lately.")
    assert (r["round_type"], r["after"], r["recent"]) == ("post-pistol", "pistol_win", True)


def test_bonus_round():
    r = one("Charlie win the bonus round.")
    assert (r["team"], r["round_type"], r["after"]) == ("Charlie", "bonus", "pistol_and_post_pistol_win")


def test_opponent_and_weakness():
    r = one("Bravo's defense is weak against Alpha.")
    assert (r["team"], r["opponent"], r["side"], r["claim"]) == ("Bravo", "Alpha", "defense", {"op": "below_league"})


def test_an_agents_ability_early_on_a_side():
    r = one("Their Sova recons early on attack.")
    assert (r["side"], r["measure"]) == ("attack", {"kind": "cast", "abilities": ["recon-bolt"], "agent": "sova",
                                                    "to_s": 20})


def test_a_kind_of_utility_with_a_buy_and_a_time():
    r = one("They rarely flash early on eco rounds.")
    assert r["measure"]["abilities"][:2] == ["flashpoint", "curveball"] and r["measure"]["to_s"] == 20
    assert (r["buy"], r["claim"]) == (["eco"], {"op": "at_most", "q": "rarely"})


@pytest.mark.parametrize("line, measure", [
    ("Their Viper mollies post-plant.", {"kind": "cast", "abilities": ["snake-bite"], "agent": "viper",
                                         "after_plant": True}),
    ("Their Viper mollies after the plant.", {"kind": "cast", "abilities": ["snake-bite"], "agent": "viper",
                                              "after_plant": True}),
    ("They smoke in the buy phase on defense.", {"kind": "cast", "abilities": ["dark-cover", "sky-smoke",
                                                 "nebula-dissipate", "cloudburst", "poison-cloud", "ruse", "cove"],
                                                 "to_s": 0}),
    ("Raze satchels in the first 10 seconds.", {"kind": "cast", "abilities": ["blast-pack"], "agent": "raze",
                                                "to_s": 10}),
    ("Their Jett holds the Op on defense.", {"kind": "has_weapon", "weapon": "operator", "agent": "jett"}),
])
def test_casts_and_an_agents_weapon(line, measure):
    assert one(line)["measure"] == measure


@pytest.mark.parametrize("line, reason, what", [
    ("Their Omen smokes A in the first 20 seconds.", "not in the data", "where the utility landed"),
    ("They use ultimates on eco rounds.", "in the data, no detector yet", "a team's ultimates"),
    ("Their Jett ults on attack.", "not in the data", "Jett's ultimate (Blade Storm is never recorded)"),
    ("They use utility to deny plants.", "in the data, no detector yet", "utility in general"),
    ("Their Jett flashes early.", "not read", "Jett has no flash"),
])
def test_utility_the_data_cannot_count(line, reason, what):
    r = one(line)
    assert r["reason"] == reason and r["what"].startswith(what)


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


@pytest.mark.parametrize("line", ["Alpha split their attack between both sites.",
                                  "Alpha have no strong lean on attack.",
                                  "Alpha split their plants evenly."])
def test_an_even_split_is_refused_not_read_as_two_leans(line):
    # "no strong lean" once read as an above-league WIN claim, and "both sites" as "usually A" plus "usually B"
    r = one(line)
    assert r["reason"] == "in the data, no detector yet" and r["what"].startswith("an even split")


@pytest.mark.parametrize("line", ["Alpha usually go A and B on Bind.", "Alpha go A or B evenly on attack."])
def test_two_sites_in_one_claim_are_refused(line):
    r = one(line)
    assert r["reason"] == "not read" and r["what"].startswith("two sites in one claim")


def test_mid_control_has_no_detector():
    assert one("Alpha win most rounds after taking mid control.")["what"] == "mid control"


def test_playstyle_refuses_the_line():
    assert one("Alpha play aggressive on defense.") == {"reason": "not in the data", "what": "playstyle"}


def test_a_buy_from_them_is_their_own_buy():
    rs = read("Alpha save after losing the pistol and Bravo take a full buy from them.")
    assert [(r["team"], r["measure"]) for r in rs] == [("Alpha", {"kind": "buy", "buy": ["eco"]}),
                                                      ("Bravo", {"kind": "buy", "buy": ["full"]})]
    assert "opp_buy" not in rs[1]


def test_after_a_lost_pistol():
    r = one("After a lost pistol Alpha usually save.")
    assert (r["after"], r["round_type"], r["measure"]) == ("pistol_loss", "post-pistol", {"kind": "buy", "buy": ["eco"]})


def test_no_bonus_round_after_a_lost_pistol():
    r = one("After a lost pistol Alpha take a full buy in the bonus round.")
    assert r["reason"] == "not read" and r["what"].startswith("a bonus round after a lost pistol")
