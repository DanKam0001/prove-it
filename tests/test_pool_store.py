"""Map pools are derived from made-up maps, not individual rounds."""
import sqlite3
from dataclasses import replace

import pytest

from proveit.config import RULES_PATH
from proveit.rules import load_rules, parse_rules_text
from proveit.store.derive import derive, is_current
from tests.synth import SCHEMA


@pytest.fixture
def pool_db():
    con = sqlite3.connect(":memory:")
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    con.executemany("INSERT INTO teams VALUES (?,?,?)", [
        ("1", "Alpha", None), ("11", "Alpha", None), ("2", "Bravo", None),
    ])
    games = [
        # The latest game on a day need not have the largest series or game id.
        ("s1", "g9", "League A", "2025-04-01T22:00:00Z", "Haven", "1", True),
        ("s2", "g1", "League A", "2025-04-01T10:00:00Z", "Haven", "1", False),
        ("s2", "g2", "League A", "2025-04-01T11:00:00Z", "Haven", "11", True),
        ("s3", "g3", "League A", "2025-05-01", "Ascent", "1", True),
        ("s4", "g4", "League A", "2025-05-02", "Ascent", "11", False),
        ("s5", "g5", "League A", "2025-05-03", "Bind", "1", True),
        ("s6", "g6", "League B", "2025-06-01", "Haven", "1", False),
        ("s7", "g7", "League B", "2025-06-02", "Haven", "11", False),
    ]
    for sid, gid, league, day, map_name, alpha, alpha_won in games:
        con.execute("INSERT OR IGNORE INTO series (series_id, league) VALUES (?,?)", (sid, league))
        con.execute("INSERT INTO games (game_id, series_id, map, started_at, valid) VALUES (?,?,?,?,1)",
                    (gid, sid, map_name, day))
        winner = alpha if alpha_won else "2"
        con.executemany("INSERT INTO rounds (series_id, game_id, round_num, atk_team_id, def_team_id, "
                        "winner_team_id) VALUES (?,?,?,?,?,?)",
                        [(sid, gid, rn, alpha, "2", winner) for rn in range(1, 14)])
    yield con
    con.close()


def pool_rows(con):
    return con.execute("SELECT team, team_id, league, map, games, maps_won, maps_lost, winning, "
                       "played_on, series_id, game_id FROM team_pool ORDER BY team, league, map").fetchall()


def test_pool_rules_are_loaded_from_toml():
    text = RULES_PATH.read_text(encoding="utf-8")
    assert load_rules().pool["min_games"] == 2
    assert parse_rules_text(text.replace("min_games = 2", "min_games = 3")).pool["min_games"] == 3


def test_pool_counts_and_latest_game(pool_db):
    result = derive(pool_db)
    assert pool_rows(pool_db) == [
        ("Alpha", "11", "League A", "ascent", 2, 1, 1, 0, "2025-05-02", "s4", "g4"),
        ("Alpha", "1", "League A", "haven", 3, 2, 1, 1, "2025-04-01", "s1", "g9"),
        ("Alpha", "11", "League B", "haven", 2, 0, 2, 0, "2025-06-02", "s7", "g7"),
        ("Bravo", "2", "League A", "ascent", 2, 1, 1, 0, "2025-05-02", "s4", "g4"),
        ("Bravo", "2", "League A", "haven", 3, 1, 2, 0, "2025-04-01", "s1", "g9"),
        ("Bravo", "2", "League B", "haven", 2, 2, 0, 1, "2025-06-02", "s7", "g7"),
    ]
    assert pool_db.execute("SELECT sum(winning), count(*) FROM team_pool WHERE league = 'League A'").fetchone() == (1, 4)
    assert result["team_pool"] == 6
    assert pool_db.execute("SELECT value FROM store_meta WHERE key = 'team_pool'").fetchone() == ("6",)
    assert is_current(pool_db)
    assert {row[1] for row in pool_db.execute("PRAGMA index_list(team_pool)")} >= {
        "ix_tp_team", "ix_tp_league", "ix_tp_map",
    }


def test_rebuild_uses_the_supplied_threshold(pool_db):
    derive(pool_db)
    result = derive(pool_db, replace(load_rules(), pool={"min_games": 3}))
    assert [(row[0], row[2], row[3], row[4]) for row in pool_rows(pool_db)] == [
        ("Alpha", "League A", "haven", 3), ("Bravo", "League A", "haven", 3),
    ]
    assert result["team_pool"] == 2
    assert pool_db.execute("SELECT value FROM store_meta WHERE key = 'team_pool'").fetchone() == ("2",)