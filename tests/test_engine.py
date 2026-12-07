import pytest

import synth
from proveit import engine, stamps
from proveit.rules import load_rules


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    path = synth.build(tmp_path_factory.mktemp("store") / "rounds.sqlite")
    c = engine.connect(path)
    yield c
    c.close()


def reading(**kw):
    r = {"team": "Alpha", "unit": "round", "measure": {"kind": "win"}, "claim": {"op": "at_least", "q": "usually"}}
    r.update(kw)
    return r


def test_team_is_every_id_with_the_name(con):
    v = engine.check(con, reading())
    assert (v["x"], v["n"]) == (48, 96)
    assert v["leagues"] == ["VCT Americas 2025"]


def test_site_counts_attack_rounds_with_a_plant(con):
    v = engine.check(con, reading(measure={"kind": "site", "site": "B"}))
    assert (v["x"], v["n"]) == (32, 48)
    assert round(v["lo"], 3) == 0.549 and round(v["hi"], 3) == 0.767
    # Bravo and Charlie never plant, so the league rate is Alpha's own: true, but not a tell.
    assert v["base"] == pytest.approx(32 / 48)
    assert v["core_stamp"] == stamps.SUPPORTED
    assert v["stamp"] == stamps.NOT_A_TELL


def test_after_pistol_win_is_the_post_pistol_round(con):
    v = engine.check(con, reading(round_type="post-pistol", after="pistol_win"))
    # Alpha wins every first-half pistol (4) and the second-half pistol in games 1 and 3 (2); it wins round 2 each
    # time and loses round 14 each time.
    assert (v["x"], v["n"]) == (4, 6)
    assert v["stamp"] == stamps.TOO_FEW
    assert len(v["rounds"]) == 6


def test_contradicted_opening_weapon(con):
    v = engine.check(con, reading(measure={"kind": "fk_weapon", "weapon": "operator"},
                                  claim={"op": "at_least", "q": "often"}))
    assert (v["x"], v["n"]) == (8, 48)
    assert v["stamp"] == stamps.CONTRADICTED


def test_about_a_rate_in_another_league(con):
    v = engine.check(con, reading(team="Delta", claim={"op": "about", "value": 0.5}))
    assert (v["x"], v["n"]) == (39, 72)
    assert v["stamp"] == stamps.SUPPORTED
    assert v["leagues"] == ["GC North America"]


def test_map_claims_count_maps(con):
    v = engine.check(con, reading(unit="map", measure={"kind": "map_win"}))
    assert (v["x"], v["n"]) == (2, 4)
    assert v["stamp"] == stamps.TOO_FEW


def test_strip_tiles_are_the_counted_rounds_in_order(con):
    v = engine.check(con, reading(side="attack", measure={"kind": "plant"}))
    assert len(v["rounds"]) == v["n"] == 48
    assert [t["round_num"] for t in v["rounds"][:3]] == [1, 2, 3]
    assert {t["map"] for t in v["rounds"]} == {"haven"}


def test_edited_sql_reruns(con):
    sql = engine.build_sql(reading(measure={"kind": "site", "site": "B"})).replace("'B'", "'A'")
    v = engine.check(con, reading(measure={"kind": "site", "site": "B"}), sql=sql)
    assert (v["x"], v["n"]) == (16, 48)


@pytest.mark.parametrize("sql", [
    "DELETE FROM team_rounds",
    "SELECT 1 AS hit; DROP TABLE rounds",
    "SELECT * FROM team_rounds",  # no hit column
    "SELECT *, won AS hit FROM no_such_table",
])
def test_bad_sql_is_a_data_error(con, sql):
    with pytest.raises(engine.DataError):
        engine.check(con, reading(), sql=sql)


def test_writes_are_refused_even_inside_a_select(con):
    with pytest.raises(engine.DataError):
        engine.run(con, "WITH x AS (SELECT 1) INSERT INTO teams SELECT 'z','z',NULL")


def test_missing_store_is_a_data_error(tmp_path):
    with pytest.raises(engine.DataError):
        engine.connect(tmp_path / "nope.sqlite")


def test_a_map_with_an_impossible_score_is_left_out(con):
    assert engine.run(con, "SELECT count(*) FROM team_rounds WHERE game_id = 'g8'")[0][0] == 0
    v = engine.check(con, reading(team="Bravo"))
    assert v["n"] == 48  # its two real maps against Alpha only


def test_skipped_round_numbers_are_closed_up(con):
    rows = engine.run(con, "SELECT round_num, grid_round, round_type FROM team_rounds "
                           "WHERE game_id = 'g7' AND team = 'Delta' ORDER BY round_num")
    assert [r[0] for r in rows] == list(range(1, 25))
    assert (rows[12][1], rows[12][2]) == (14, "pistol")


def test_closed_up_rounds_keep_their_own_players(con):
    # Echo's Jett carries an Operator from GRID round 3 on; round 11 is GRID round 12, not a missing round
    rows = engine.run(con, "SELECT round_num, weapons, agents FROM team_rounds "
                           "WHERE game_id = 'g7' AND team = 'Echo' ORDER BY round_num")
    assert all(",jett," in r[2] for r in rows)
    assert [r[0] for r in rows if ",operator," in r[1]] == list(range(3, 25))


def test_wilson_matches_a_known_value():
    lo, hi = stamps.wilson(32, 48, load_rules().z)
    assert (round(lo, 3), round(hi, 3)) == (0.549, 0.767)
