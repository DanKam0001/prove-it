"""Independent pool labels on made-up map results."""
from copy import deepcopy
import json

from eval import label_by_count as counter
from eval import validate_hunches


def reading(**changes):
    h = {"observable": True, "team": "Alpha", "opponent": None, "side": None, "map": None, "half": None,
         "round_type": None, "after": None, "buy": None, "opp_buy": None, "planted": None, "recent": None,
         "unit": "pool", "measure": {"kind": "map_pool"}, "claim": {"op": "above_league"}}
    return {**h, **changes}


def fixture():
    meta = {"team_ids": {"Alpha": {"a1", "a2"}, "Bravo": {"b"}}}
    maps = []

    def add(team, league, name, outcomes, dates):
        for won, date in zip(outcomes, dates):
            maps.append({"team": team, "league": league, "map": name, "won": won, "date": date})

    add("a1", "L1", "bind", [True, False], ["2025-01-01", "2025-02-01"])
    add("a2", "L1", "bind", [True], ["2025-08-01"])
    add("a1", "L1", "lotus", [True, False], ["2025-03-01", "2025-04-01"])
    add("a1", "L1", "pearl", [True], ["2025-04-01"])
    add("a1", "L2", "bind", [True], ["2025-04-01"])
    add("b", "L1", "bind", [True, True, False], ["2025-01-01"] * 3)
    add("b", "L1", "lotus", [False, False], ["2025-01-01"] * 2)
    add("b", "L2", "bind", [True, True], ["2025-01-01"] * 2)
    data = {"maps": maps, "rows": [{"team": "a2", "date": "2025-08-01"}]}
    rules, _ = counter.load_rules()
    return data, meta, rules


def test_pool_groups_all_ids_and_uses_winning_records_and_relevant_leagues():
    data, meta, rules = fixture()
    out = counter.label(reading(), data, meta, rules)
    assert (out["x"], out["n"], out["base_x"], out["base_n"], out["base"]) == (1, 2, 2, 4, 0.5)
    assert out["leagues"] == ["L1"]
    assert out["recent"] == {"since": "2025-05-03", "x": 1, "n": 1, "stamp": "TOO FEW ROUNDS"}


def test_pool_min_games_comes_from_rules():
    data, meta, rules = fixture()
    rules = deepcopy(rules)
    rules["pool"]["min_games"] = 3
    out = counter.label(reading(), data, meta, rules)
    assert (out["x"], out["n"], out["base_x"], out["base_n"]) == (1, 1, 2, 2)


def test_recent_uses_latest_pool_row_but_whole_record_for_its_win_and_league_base():
    data, meta, rules = fixture()
    out = counter.label(reading(recent=True), data, meta, rules)
    assert (out["x"], out["n"], out["base_x"], out["base_n"]) == (1, 1, 2, 4)
    assert "recent" not in out


def test_empty_pool_and_unknown_team():
    data, meta, rules = fixture()
    rules = deepcopy(rules)
    rules["pool"]["min_games"] = 4
    out = counter.label(reading(), data, meta, rules)
    assert (out["x"], out["n"], out["base_x"], out["base_n"], out["stamp"]) == (0, 0, 0, 0, "TOO FEW ROUNDS")
    assert counter.label(reading(team="Unknown"), data, meta, rules) == {
        "stamp": "CAN'T OBSERVE", "reason": "team not in the data"}


def test_pool_validator_rejects_mismatched_unit_and_filters():
    assert validate_hunches.check_reading(reading()) == []
    assert "map pool needs pool unit and measure" in validate_hunches.check_reading(reading(unit="map"))
    assert "pool cannot have map, opponent or round filters" in validate_hunches.check_reading(reading(side="attack"))
    assert "pool cannot have map, opponent or round filters" in validate_hunches.check_reading(reading(map="bind"))


def test_relabelled_hunches_are_valid_and_keep_the_old_readings():
    items = {it["id"]: it for it in (json.loads(line) for line in validate_hunches.HUNCHES.read_text(
        encoding="utf-8").splitlines() if line.strip())}
    for ident, team in (("p11", "Fnatic"), ("p51", "Cloud9")):
        item = items[ident]
        assert item["hand"] == [reading(team=team)]
        assert item["hand_before"][0]["reason"] == "in the data, no detector yet"
        assert item["relabelled"] == {"on": "2026-12-25", "why": "map pool detector added (rules.md 3b); "
                                                                     "the old hand label said no detector yet"}
        assert validate_hunches.check_reading(item["hand"][0]) == []
    assert items["p37"]["hand"][0]["what"] == "map pool share"