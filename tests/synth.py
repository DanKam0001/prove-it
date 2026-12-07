"""A tiny made-up round store with counts known by construction. No GRID data is used anywhere in the tests.

Leagues: "VCT Americas 2025" (Alpha, Bravo, Charlie) and "Game Changers North America" (Delta, Echo).
Alpha has two team ids (1 and 11) to exercise name-based team identity.

Every VCT game is Alpha vs someone on haven, 24 rounds, Alpha attacks first:
  - Alpha wins rounds 1-13 when it is the series' odd game, else rounds 1-11 (11-13 loss).
  - Alpha plants on every attack round; plant at B on rounds 1-8, at A on 9-12.
  - Alpha gets the first kill on even rounds, with "operator" on rounds 2 and 4, else "vandal".
GC: Delta vs Echo, 3 games on lotus, 24 rounds; Delta wins the odd rounds and round 24 (13-11).
  Game g7's feed skips round number 11 (GRID numbers 1-10, 12-25): the store closes the gap.
Bravo vs Charlie, game g8: a 14-6 score no map can end on, so the whole map is left out.
Ability casts exist for g1-g3 only (g4 has none):
  - Alpha's Sova: recon-bolt at 5 s on rounds 1-6 and at 40 s on rounds 7-12.
  - Alpha's Viper: snake-bite at 50 s on rounds 1-12 (after the plant on rounds 1-4, which plant at 25 s).
  - Alpha's Omen: dark-cover in the buy phase (-5 s) on rounds 1 and 13.
  - The opponent's Fade: haunt at 5 s on every round.
Positions exist on haven only (made up, in cm): one kill per point of a 1000 cm lattice in every game; the round's
first kill always from FIRST_KILLER to FIRST_VICTIM; casts from where SPAWN and CAST_AT put them.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from proveit.store.derive import derive

SCHEMA = Path(__file__).resolve().parents[1] / "proveit" / "store" / "schema.sql"
HAVEN = {"A": (6309, -9226), "B": (1885, -9231)}
LOTUS_C = (6677, -4266)
ALPHA_AGENTS = ["jett", "sova", "omen", "viper", "killjoy"]
OTHER_AGENTS = ["raze", "fade", "astra", "cypher", "sage"]
LATTICE = [(x, y) for x in range(0, 9000, 1000) for y in range(-12000, -1000, 1000)]
FIRST_KILLER, FIRST_VICTIM = (3000, -6000), (5000, -8000)
SPAWN = {"attack": (4000, -2500), "defense": (4000, -11500)}  # where the buy-phase casts are
CAST_AT = {"haunt": (6000, -5000), "recon-bolt": (2000, -4000), "snake-bite": (2000, -9000)}

VCT_GAMES = [  # (series, game, date, Alpha id, opponent id)
    ("s1", "g1", "2025-03-01T18:00:00Z", "1", "2"),
    ("s2", "g2", "2025-04-01T18:00:00Z", "1", "3"),
    ("s3", "g3", "2025-05-01T18:00:00Z", "11", "2"),
    ("s4", "g4", "2025-06-01T18:00:00Z", "11", "3"),
]
GC_GAMES = [("s5", "g5", "2025-05-10T18:00:00Z"), ("s6", "g6", "2025-05-11T18:00:00Z"),
            ("s7", "g7", "2025-05-12T18:00:00Z")]


def _players(con, game, rn, team, agents, loadout):
    for i, a in enumerate(agents):
        con.execute("INSERT INTO round_players VALUES (?,?,?,?,?,?,?,?,?)",
                    (game, rn, team, f"{team}p{i}", f"P{team}{i}", a, loadout // 5, 0,
                     "operator,ghost" if (a == "jett" and rn > 2) else "classic"))


def _casts(con, sid, game, rn, alpha, opp):
    side = {alpha: "attack" if rn <= 12 else "defense", opp: "defense" if rn <= 12 else "attack"}
    rows = [(f"{opp}p1", opp, "fade", "haunt", 5.0)]
    if rn <= 12:
        rows += [(f"{alpha}p1", alpha, "sova", "recon-bolt", 5.0 if rn <= 6 else 40.0),
                 (f"{alpha}p3", alpha, "viper", "snake-bite", 50.0)]
    if rn in (1, 13):
        rows.append((f"{alpha}p2", alpha, "omen", "dark-cover", -5.0))
    con.executemany("INSERT INTO casts (series_id, game_id, round_num, t_s, player_id, team_id, side, agent, ability, "
                    "x, y) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    [(sid, game, rn, t, p, team, side[team], a, ab, *CAST_AT.get(ab, SPAWN[side[team]]))
                     for p, team, a, ab, t in rows])


def _loadouts(rn):
    if rn in (1, 13):
        return 4000, 4000
    if rn in (2, 14):
        return 22000, 6000  # attack full, defense eco after losing the pistol
    return 21000, 21000


def build(path: Path) -> Path:
    con = sqlite3.connect(path)
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    con.executemany("INSERT INTO teams VALUES (?,?,?)", [
        ("1", "Alpha", None), ("11", "Alpha", None), ("2", "Bravo", None), ("3", "Charlie", None),
        ("4", "Delta", None), ("5", "Echo", None)])
    for gi, (sid, gid, start, alpha, opp) in enumerate(VCT_GAMES):
        con.execute("INSERT INTO series VALUES (?,?,?,?,?)", (sid, "VCT Americas 2025", "Stage 1",
                                                              "VCT Americas 2025", start))
        con.execute("INSERT INTO games VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (gid, sid, 1, "Haven", start, 1, 1, None, None, None, None))
        alpha_wins = 13 if gi % 2 == 0 else 11
        for rn in range(1, 25):
            atk, dfn = (alpha, opp) if rn <= 12 else (opp, alpha)
            atk_lo, def_lo = _loadouts(rn)
            winner = alpha if rn <= alpha_wins else opp
            planted = rn <= 12
            px, py = (HAVEN["B"] if rn <= 8 else HAVEN["A"]) if planted else (None, None)
            fk_team = alpha if rn % 2 == 0 else opp
            weapon = ("operator" if rn in (2, 4) else "vandal")
            con.execute(f"INSERT INTO rounds VALUES ({','.join('?' * 31)})", (
                sid, gid, rn, None, atk, dfn, atk_lo, def_lo, 0, 0, winner, "opponentEliminated",
                int(planted), px, py, 25.0 if rn <= 4 else 80.0 if planted else None, None, None, 0, 0,
                fk_team, None, None, weapon, 10.0, *FIRST_KILLER, *FIRST_VICTIM, None, None))
            _players(con, gid, rn, alpha, ALPHA_AGENTS, atk_lo if atk == alpha else def_lo)
            _players(con, gid, rn, opp, OTHER_AGENTS, def_lo if atk == alpha else atk_lo)
            if gid != "g4":
                _casts(con, sid, gid, rn, alpha, opp)
        con.executemany("INSERT INTO kills (series_id, game_id, round_num, kx, ky, vx, vy) VALUES (?,?,?,?,?,?,?)",
                        [(sid, gid, 1 + i % 24, x, y, x, y) for i, (x, y) in enumerate(LATTICE)])
    for sid, gid, start in GC_GAMES:
        con.execute("INSERT INTO series VALUES (?,?,?,?,?)", (sid, "Game Changers 2025: North America",
                                                              "Stage 1", "GC North America", start))
        con.execute("INSERT INTO games VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (gid, sid, 1, "Lotus", start, 1, 1, None, None, None, None))
        for rn in range(1, 25):
            grid_rn = rn + 1 if (gid == "g7" and rn >= 11) else rn
            atk, dfn = ("4", "5") if rn <= 12 else ("5", "4")
            winner = "4" if (rn % 2 or rn == 24) else "5"
            con.execute(f"INSERT INTO rounds VALUES ({','.join('?' * 31)})", (
                sid, gid, grid_rn, None, atk, dfn, 21000, 21000, 0, 0, winner, "opponentEliminated",
                1, *LOTUS_C, 50.0, None, None, 0, 0, winner, None, None, "vandal", 10.0,
                None, None, None, None, None, None))
            _players(con, gid, grid_rn, "4", OTHER_AGENTS, 21000)
            _players(con, gid, grid_rn, "5", ALPHA_AGENTS, 21000)
    con.execute("INSERT INTO series VALUES (?,?,?,?,?)", ("s8", "VCT Americas 2025", "Stage 1", "VCT Americas 2025",
                                                          "2025-06-02T18:00:00Z"))
    con.execute("INSERT INTO games VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                ("g8", "s8", 1, "Haven", "2025-06-02T18:00:00Z", 1, 1, None, None, None, None))
    for rn in range(1, 21):
        con.execute(f"INSERT INTO rounds VALUES ({','.join('?' * 31)})", (
            "s8", "g8", rn, None, "2", "3", 21000, 21000, 0, 0, "2" if rn <= 14 else "3", "opponentEliminated",
            0, None, None, None, None, None, 0, 0, "2", None, None, "vandal", 10.0, None, None, None, None,
            None, None))
    con.commit()
    derive(con)
    con.close()
    return path
