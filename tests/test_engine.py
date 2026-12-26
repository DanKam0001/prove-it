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


def test_after_a_round_win_or_loss_is_the_previous_round_of_the_half(con):
    got = [engine.check(con, reading(after=a)) for a in ("round_win", "round_loss")]
    # Alpha wins rounds 1-13 in games 1 and 3, 1-11 in games 2 and 4; pistols have no previous round
    assert [(v["x"], v["n"]) for v in got] == [(42, 46), (0, 42)]


def test_previous_buy_is_the_teams_own(con):
    got = con.execute("SELECT round_num, prev_buy, COUNT(*) FROM team_rounds WHERE team = 'Alpha'"
                      " AND round_num IN (1, 2, 3, 15) GROUP BY 1, 2 ORDER BY 1").fetchall()
    # Alpha buys full on attack in round 2 and 6000 (semi-eco) on defense in round 14
    assert [tuple(r) for r in got] == [(1, None, 4), (2, "pistol", 4), (3, "full", 4), (15, "semi-eco", 4)]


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


def test_cast_counts_rounds_in_games_with_cast_data(con):
    recon = {"kind": "cast", "abilities": ["recon-bolt"], "agent": "sova"}
    v = engine.check(con, reading(side="attack", measure=recon))
    assert (v["x"], v["n"]) == (36, 36)  # g4 has no casts, so its rounds are not counted
    v = engine.check(con, reading(side="attack", measure={**recon, "to_s": 20}))
    assert (v["x"], v["n"]) == (18, 36)


def test_cast_is_the_teams_own(con):
    # the opponent's Fade uses Haunt every round; only Alpha's Recon Bolts count
    v = engine.check(con, reading(measure={"kind": "cast", "abilities": ["recon-bolt", "haunt"]}))
    assert (v["x"], v["n"]) == (36, 72)


def test_cast_in_the_buy_phase_and_after_the_plant(con):
    v = engine.check(con, reading(measure={"kind": "cast", "abilities": ["dark-cover", "sky-smoke"], "to_s": 0}))
    assert (v["x"], v["n"]) == (6, 72)
    v = engine.check(con, reading(side="attack", planted=True,
                                  measure={"kind": "cast", "abilities": ["snake-bite"], "agent": "viper",
                                           "after_plant": True}))
    assert (v["x"], v["n"]) == (12, 36)


def test_an_agent_the_team_never_plays_has_no_rounds(con):
    v = engine.check(con, reading(measure={"kind": "cast", "abilities": ["blast-pack"], "agent": "raze"}))
    assert v["n"] == 0


def test_an_agents_weapon_is_that_players(con):
    jett = {"kind": "has_weapon", "weapon": "operator", "agent": "jett"}
    got = [engine.check(con, reading(side=side, measure=m))
           for side, m in [("defense", jett), ("attack", jett), ("defense", {**jett, "agent": "sova"})]]
    # Alpha's Jett carries an Operator from round 3 on; its Sova never does
    assert [(v["x"], v["n"]) for v in got] == [(48, 48), (40, 48), (0, 48)]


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


@pytest.mark.parametrize("op,lo,hi,base,want", [
    ("at_least", 0.65, 0.85, 0.75, True),    # the league inside the team's range
    ("at_least", 0.65, 0.85, 0.87, True),    # the league does it more often: true, but not this team's habit
    ("at_least", 0.65, 0.85, 0.55, False),   # clear of the league: a tell
    ("at_most", 0.05, 0.15, 0.10, True),
    ("at_most", 0.05, 0.15, 0.03, True),     # the league does it even less often
    ("at_most", 0.05, 0.15, 0.30, False),
    ("at_least", 0.65, 0.85, None, False),
])
def test_true_but_not_a_tell_when_the_league_does_it_at_least_as_often(op, lo, hi, base, want):
    assert stamps.not_a_tell(lo, hi, {"op": op}, base) is want
    assert stamps.final(stamps.SUPPORTED, lo, hi, {"op": op}, base, None) == (stamps.NOT_A_TELL if want
                                                                              else stamps.SUPPORTED)
