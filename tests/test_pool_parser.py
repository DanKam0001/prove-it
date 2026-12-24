"""Map-pool readings on made-up lines, without a store."""
import pytest

from proveit import vocab
from proveit.parse import parse_line
from proveit.parse.words import claim_words


TEAMS = ("Alpha", "Bravo")
POSITIVE = "big bigger biggest deep deeper wide wider broad versatile strong good better best great".split()
NEGATIVE = "small smaller shallow narrow thin weak bad worse worst limited".split()


def read(line, teams=("Alpha",), map=None):  # noqa: A002
    return parse_line(line, teams=list(teams), map=map, known_teams=TEAMS)


@pytest.mark.parametrize("word, op", [(w, "above_league") for w in POSITIVE] +
                                    [(w, "below_league") for w in NEGATIVE])
def test_pool_words(word, op):
    assert read(f"Alpha has a {word} map pool.") == [{
        "observable": True, "team": "Alpha", "opponent": None, "side": None, "map": None, "half": None,
        "round_type": None, "after": None, "buy": None, "opp_buy": None, "planted": None,
        "recent": None, "unit": "pool", "measure": {"kind": "map_pool"}, "claim": {"op": op},
    }]


@pytest.mark.parametrize("line, team", [
    ("However, Fnatic boast a very versatile map pool.", "Fnatic"),
    ("C9' map pool is much bigger and better.", "Cloud9"),
])
def test_example_lines(line, team):
    r, = parse_line(line)
    assert (r["team"], r["unit"], r["measure"], r["claim"]) == (
        team, "pool", {"kind": "map_pool"}, {"op": "above_league"})


@pytest.mark.parametrize("line", [
    "Haven has been a staple of the G2 map pool throughout 2025.",
    "Haven is a staple for Alpha.",
    "Alpha has a strong map pool on Haven.",
    "Alpha has a strong map pool like Pearl.",
    "Alpha has a map pool.",
    "Alpha has a dominant map pool.",
    "Alpha has a strong map pool compared with Bravo.",
    "Alpha's map pool is bigger than Bravo's.",
    "Alpha has a strong map pool on attack.",
    "Alpha has a strong map pool on defense.",
    "Alpha has a strong map pool on both sides.",
    "Alpha has a strong map pool in the second half.",
    "Alpha has a strong map pool in pistol rounds.",
    "Alpha has a strong map pool after an eco.",
    "Alpha has a strong map pool on full buys.",
    "Alpha has a strong map pool against opponents.",
    "Alpha has a strong map pool after planting.",
    "Alpha's map pool is not strong.",
    "Alpha never has a strong map pool.",
    "Alpha has a strong and weak map pool.",
])
def test_pool_exclusions(line):
    assert read(line) == [{"observable": False, "reason": "in the data, no detector yet", "what": "map pool share"}]


def test_map_heading_does_not_limit_a_pool():
    r, = read("Alpha has a big map pool.", map="haven")
    assert r["unit"] == "pool" and r["map"] is None


def test_recent_pool_and_repeated_subject():
    r, = read("Alpha's map pool has lately been bigger than Alpha's old pool.")
    assert (r["team"], r["recent"], r["opponent"]) == ("Alpha", True, None)


def test_named_subject_overrides_heading():
    r, = read("Bravo has a strong map pool.")
    assert r["team"] == "Bravo" and r["opponent"] is None


def test_other_unsupported_claim_is_not_silently_ignored():
    assert read("Alpha has a strong map pool and rotates often.") == [
        {"observable": False, "reason": "in the data, no detector yet", "what": "rotations"}]


def test_pool_words_are_not_general_strength_words():
    general = {word for _, _, word in claim_words()}
    assert not set(POSITIVE + NEGATIVE).difference({"strong", "good", "best", "great", "weak", "bad", "worst"}) & general
    r, = read("Alpha has big pistol rounds.")
    assert r.get("claim") != {"op": "above_league"}


def test_vocab_lists_pool():
    fields = vocab.field_list()
    assert "pool" in fields["reading"]["unit"]
    assert "map_pool" in fields["measure"]["kind"]