"""A schematic map under a verdict, drawn only from the store's own positions.

No map image, logo or artwork is used. A map's floor is the grid of cells where kills happened (killer and victim)
or abilities were cast in the buy phase, over every game on that map in the store. The frame is turned so the
attackers' buy-phase spawn is at the bottom and the defenders' at the top, so it does not keep the in-game minimap's
orientation. Walls, doors and heights are not in the data. Site letters are the centres in sites.py. derive builds
every map's frame once into the store's map_frames table.

On it go the positions behind one card, from exactly the rounds the card counted:
  - a cast claim: where the caster stood for each cast that made the claim hold (not where the ability landed);
  - a first kill or first death claim: where the team's player stood in the round's first duel;
  - any other round claim: where the spike went down, in the counted rounds that had a plant.
A claim about whole maps has no positions. The local app draws it; the hosted copy never carries a position.
"""
from __future__ import annotations

import json
import math
import sqlite3
from collections import Counter

from . import engine
from .rules import Rules
from .sites import SITE_CENTRES

CELLS = 60      # grid cells along the frame's longer side
FLOOR_MIN = 3   # a cell is floor when at least this many positions fall in it
UNIT = 4        # SVG units per cell
TRIM = 0.01     # the frame is the 1st-99th percentile box of the positions, plus PAD of its longer side
PAD = 0.1
DUEL = ("first_kill", "first_death", "fk_weapon")
NEED = ("game_id", "grid_round", "team_id", "map", "hit")
PUBLIC = ("map", "w", "h", "path", "sites", "spawns", "positions")


def build(map_name: str, positions: list[tuple[float, float]], spawns: dict[str, tuple[float, float]]) -> dict:
    """One map's outline and the turn that puts world positions (cm) on it, as plain JSON."""
    sites = SITE_CENTRES.get(map_name.lower(), {})
    cx, cy = [c[0] for c in sites.values()], [c[1] for c in sites.values()]
    xs = sorted([p[0] for p in positions] or cx or [0.0])
    ys = sorted([p[1] for p in positions] or cy or [0.0])
    q = lambda a, f: a[int(f * (len(a) - 1))]
    x0, x1 = min([q(xs, TRIM)] + cx), max([q(xs, 1 - TRIM)] + cx)
    y0, y1 = min([q(ys, TRIM)] + cy), max([q(ys, 1 - TRIM)] + cy)
    pad = PAD * max(x1 - x0, y1 - y0, 1000.0)
    f = {"map": map_name, "box": [x0 - pad, x1 + pad, y0 - pad, y1 + pad], "positions": len(positions)}
    spawns = {s: p for s, p in spawns.items() if inside(f, *p)}
    phi = 0.0
    if len(spawns) == 2:  # attack spawn straight below defense once y points down the screen
        (ax, ay), (dx, dy) = spawns["attack"], spawns["defense"]
        phi = -math.pi / 2 - math.atan2(ay - dy, ax - dx)
    c, s = math.cos(phi), math.sin(phi)
    corners = [(x * c - y * s, x * s + y * c) for x in f["box"][:2] for y in f["box"][2:]]
    rx0, rx1 = min(p[0] for p in corners), max(p[0] for p in corners)
    ry0, ry1 = min(p[1] for p in corners), max(p[1] for p in corners)
    cell = max(rx1 - rx0, ry1 - ry0) / CELLS
    cols, rows = math.ceil((rx1 - rx0) / cell), math.ceil((ry1 - ry0) / cell)
    f.update(turn=[c, s, rx0, ry1, cell], w=cols * UNIT, h=rows * UNIT)
    counts = Counter((min(int(X / UNIT), cols - 1), min(int(Y / UNIT), rows - 1))
                     for X, Y in (place(f, *p) for p in positions if inside(f, *p)))
    f["path"] = _outline(counts, cols, rows)
    f["sites"] = [[k, *place(f, *p)] for k, p in sorted(sites.items())]
    f["spawns"] = {k: list(place(f, *p)) for k, p in spawns.items()}
    return f


def inside(f: dict, x: float, y: float) -> bool:
    b = f["box"]
    return b[0] <= x <= b[1] and b[2] <= y <= b[3]


def place(f: dict, x: float, y: float) -> tuple[float, float]:
    """SVG position of a world position (cm); y grows down the screen."""
    c, s, rx0, ry1, cell = f["turn"]
    return round((x * c - y * s - rx0) / cell * UNIT, 1), round((ry1 - (x * s + y * c)) / cell * UNIT, 1)


def _outline(counts: Counter, cols: int, rows: int) -> str:
    """SVG path of the floor cells, one rectangle per run of cells in a row. A cell with floor on at least three of
    its four sides is floor too, which closes one-cell gaps."""
    floor = {c for c, n in counts.items() if n >= FLOOR_MIN}
    near = lambda i, j: sum((a, b) in floor for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)))
    floor |= {(i, j) for i in range(cols) for j in range(rows) if near(i, j) >= 3}
    out = []
    for j in range(rows):
        i = 0
        while i < cols:
            if (i, j) in floor:
                k = i
                while (k + 1, j) in floor:
                    k += 1
                out.append(f"M{i * UNIT} {j * UNIT}h{(k - i + 1) * UNIT}v{UNIT}h-{(k - i + 1) * UNIT}z")
                i = k
            i += 1
    return "".join(out)


def frame(con: sqlite3.Connection, map_name: str) -> dict:
    """Build one map's frame from every kill and buy-phase cast on it (about a second on a big map)."""
    games = "SELECT DISTINCT game_id FROM team_maps WHERE map = ?"
    kills = engine.run(con, f"SELECT kx, ky FROM kills WHERE game_id IN ({games}) AND kx IS NOT NULL UNION ALL "
                            f"SELECT vx, vy FROM kills WHERE game_id IN ({games}) AND vx IS NOT NULL",
                       (map_name, map_name))
    buy = engine.run(con, f"SELECT x, y, side FROM casts WHERE game_id IN ({games}) AND t_s < 0 AND x IS NOT NULL",
                     (map_name,))
    spawns = {}
    for side in ("attack", "defense"):
        at = [(r[0], r[1]) for r in buy if r[2] == side]
        if at:
            spawns[side] = (sorted(p[0] for p in at)[len(at) // 2], sorted(p[1] for p in at)[len(at) // 2])
    return build(map_name, [(r[0], r[1]) for r in kills] + [(r[0], r[1]) for r in buy], spawns)


def build_all(con: sqlite3.Connection) -> int:
    """The map_frames table: one frame per map, so the app never builds one while a coach waits."""
    con.execute("DROP TABLE IF EXISTS map_frames")
    con.execute("CREATE TABLE map_frames (map TEXT PRIMARY KEY, frame TEXT)")
    maps = [r[0] for r in con.execute("SELECT DISTINCT map FROM team_maps ORDER BY map")]
    con.executemany("INSERT INTO map_frames VALUES (?,?)", [(m, json.dumps(frame(con, m))) for m in maps])
    return len(maps)


def stored(con: sqlite3.Connection, map_name: str) -> dict:
    """The frame derive stored, or one built now when the store predates map_frames."""
    has = engine.run(con, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'map_frames'")
    row = engine.run(con, "SELECT frame FROM map_frames WHERE map = ?", (map_name,)) if has else []
    return json.loads(row[0][0]) if row else frame(con, map_name)


def minimap(con: sqlite3.Connection, reading: dict, sql: str | None = None, rules: Rules | None = None) -> dict:
    """The card's counted rounds as positions, one schematic per map, the map with most counted rounds first."""
    if reading.get("unit") in ("map", "pool"):
        return {"why": "A claim about whole maps has no positions to draw.", "maps": []}
    _, rows, _ = engine.counted(con, reading, sql, rules)
    if not rows:
        return {"why": "No rounds were counted, so there is nothing to draw.", "maps": []}
    missing = [c for c in NEED if c not in rows[0].keys()]
    if missing:
        return {"why": f"The edited query does not return {', '.join(missing)}, so its rounds cannot be placed.",
                "maps": []}
    hit = {(r["game_id"], r["grid_round"]): int(bool(r["hit"])) for r in rows}
    team_id = {(r["game_id"], r["grid_round"]): r["team_id"] for r in rows}
    map_of = {r["game_id"]: r["map"] for r in rows}
    games = sorted(map_of)
    marks = ",".join("?" * len(games))
    m = reading["measure"]
    if m["kind"] == "cast":
        what = "Where the caster stood for each cast that made the claim hold (not where it landed)"
        got = [tuple(r) for r in engine.run(
            con, f"SELECT team_rounds.game_id, team_rounds.grid_round, c.x, c.y FROM team_rounds "
                 f"JOIN casts c ON {engine.cast_match(m)} "
                 f"WHERE team_rounds.team = ? AND team_rounds.game_id IN ({marks}) AND c.x IS NOT NULL",
            (reading["team"], *games))]
    elif m["kind"] in DUEL:
        what = "Where their player stood in the round's first duel"
        got = []
        for g, rn, fk_team, fx, fy, vx, vy in engine.run(
                con, f"SELECT game_id, round_num, fk_team_id, fk_x, fk_y, fv_x, fv_y FROM rounds "
                     f"WHERE game_id IN ({marks})", games):
            if (g, rn) in team_id:
                got.append((g, rn, *((fx, fy) if fk_team == team_id[(g, rn)] else (vx, vy))))
    else:
        what = "Where the spike went down, in the counted rounds that had a plant"
        got = [tuple(r) for r in engine.run(
            con, f"SELECT game_id, round_num, plant_x, plant_y FROM rounds WHERE game_id IN ({marks}) "
                 f"AND plant_x IS NOT NULL", games)]
    by_map: dict[str, dict] = {}
    for key in hit:
        mp = map_of[key[0]]
        if mp not in by_map:
            by_map[mp] = {"frame": stored(con, mp), "rounds": 0, "placed": set(), "points": []}
        by_map[mp]["rounds"] += 1
    for g, rn, x, y in got:
        d = by_map[map_of[g]]
        if (g, rn) in hit and x is not None and y is not None and inside(d["frame"], x, y):
            d["placed"].add((g, rn))
            d["points"].append([*place(d["frame"], x, y), hit[(g, rn)]])
    maps = [{**{k: d["frame"][k] for k in PUBLIC}, "rounds": d["rounds"], "placed": len(d["placed"]),
             "points": sorted(d["points"], key=lambda p: p[2])}  # the rounds where the claim held go on top
            for d in sorted(by_map.values(), key=lambda d: -d["rounds"])]
    return {"what": what, "kind": m["kind"], "n": len(rows), "placed": sum(x["placed"] for x in maps), "maps": maps}
