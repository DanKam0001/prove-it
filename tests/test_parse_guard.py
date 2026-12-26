"""Lines the parser cannot read yet say so instead of coming back as a card on another count."""
import pytest

from proveit.parse.grammar import NOT_READ, parse_line


def _one(line: str) -> dict:
    out = parse_line(line, teams=["Cloud9"])
    assert len(out) == 1
    return out[0]


@pytest.mark.parametrize("line, what", [
    ("They lose most rounds on an eco.", '"lose" claim'),
    ("They lose most pistols on defense.", '"lose" claim'),
    ("They win most rounds when they get the first kill.", "after the opening duel"),
    ("They win most rounds after losing the opening duel.", "after the opening duel"),
    ("They convert most first kills into round wins.", "after the opening duel"),
    ("Their Jett gets the first kill.", "one agent's first kills"),
    ("Their Chamber gets the opening pick on defense.", "one agent's first kills"),
])
def test_not_read_yet(line, what):
    r = _one(line)
    assert r.get("observable") is False and r["reason"] == NOT_READ and what in r["what"]


@pytest.mark.parametrize("line, measure", [
    ("They win most opening duels.", {"kind": "first_kill"}),
    ("They win the opening duel on attack.", {"kind": "first_kill"}),
    ("They lose the opening duel on defense.", {"kind": "first_death"}),
    ("They give up the first kill on defense.", {"kind": "first_death"}),
    ("They get the first kill in most rounds.", {"kind": "first_kill"}),
    ("They win most rounds after losing the pistol.", {"kind": "win"}),
    ("Cloud9 force buy after losing the pistol.", {"kind": "buy", "buy": ["semi-eco", "semi-buy"]}),
    ("Their Operator gets the first kill on defense.", {"kind": "fk_weapon", "weapon": "operator"}),
    ("They get the first kill with the Operator on defense.", {"kind": "fk_weapon", "weapon": "operator"}),
])
def test_still_read(line, measure):
    assert _one(line)["measure"] == measure


@pytest.mark.parametrize("line, op", [
    ("Their Operator gets the first kill on defense more than other teams.", "above_league"),
    ("They go B on attack more often than other teams.", "above_league"),
    ("They save less often than other teams.", "below_league"),
])
def test_compared_with_other_teams_is_a_league_claim(line, op):
    assert _one(line)["claim"] == {"op": op}
