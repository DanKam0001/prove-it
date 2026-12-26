"""Map evidence for the hosted copy and the live paste box: a binned chart, never a position.

The local app draws every counted round on the schematic (minimap.py). The GRID licence lets results, statistics
and charts derived from the data be shown in demos (4b) but not the data or a derivative that rebuilds it (3a), so
what leaves the PC is a heat chart instead: the schematic's floor and the positions where the claim held, both binned
into a GRID-wide grid of cells, each cell shaded by how many of those rounds fell in it. Site letters and the attack
spawn are placed on the same grid. One chart per card, for the map with the most counted rounds, and only for the
utility and Operator claims (ability casts and first duels), where where-it-happened is the evidence.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from . import engine
from .minimap import DUEL, UNIT, minimap
from .rules import load_rules

GRID = 24
KINDS = ("cast",) + DUEL
PX = 12  # SVG units per chart cell
WHAT = {"cast": "where the caster stood for each cast that made the claim hold (not where it landed)",
        "first_kill": "where their player stood in the first duels the claim counts",
        "first_death": "where their player stood in the first duels the claim counts",
        "fk_weapon": "where their player stood in the opening kills the claim counts"}
RUN = re.compile(r"M([\d.]+) ([\d.]+)h([\d.]+)")


def wanted(card: dict) -> bool:
    r = card.get("reading") or {}
    return bool(card.get("n")) and r.get("observable", True) and r.get("unit", "round") == "round" and \
        (r.get("measure") or {}).get("kind") in KINDS


def heat(m: dict, kind: str = "", grid: int = GRID) -> dict:
    """One map of a minimap() result as a binned chart: SVG text plus a caption; no position goes in."""
    size = max(m["w"], m["h"]) / grid
    cols, rows = math.ceil(m["w"] / size), math.ceil(m["h"] / size)
    cell = lambda x, y: (min(int(x // size), cols - 1), min(int(y // size), rows - 1))
    floor = set()
    for x, y, w in RUN.findall(m["path"]):
        x, y, w = float(x), float(y), float(w)
        for k in range(int(round(w / UNIT))):
            floor.add(cell(x + (k + 0.5) * UNIT, y + UNIT / 2))
    held = Counter(cell(x, y) for x, y, hit in m["points"] if hit)
    top = max(held.values(), default=1)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {cols * PX} {rows * PX}" class="heat" '
             f'role="img" aria-label="{m["map"]}">']
    for j in range(rows):  # the floor as one rect per run of cells in a row
        i = 0
        while i < cols:
            if (i, j) in floor:
                k = i
                while (k + 1, j) in floor:
                    k += 1
                parts.append(f'<rect x="{i * PX}" y="{j * PX}" width="{(k - i + 1) * PX}" height="{PX}" class="fl"/>')
                i = k
            i += 1
    for (i, j), n in sorted(held.items()):
        parts.append(f'<rect x="{i * PX}" y="{j * PX}" width="{PX}" height="{PX}" class="hc" '
                     f'fill-opacity="{0.3 + 0.7 * n / top:.2f}"/>')
    for name, x, y in m.get("sites", []):
        i, j = cell(x, y)
        parts.append(f'<text x="{i * PX + PX / 2:g}" y="{j * PX + PX * 0.8:.1f}" class="st">{name}</text>')
    if "attack" in m.get("spawns", {}):
        i, j = cell(*m["spawns"]["attack"])
        parts.append(f'<text x="{i * PX + PX / 2:g}" y="{j * PX + PX * 0.8:.1f}" class="sp">ATK</text>')
    parts.append("</svg>")
    n_held = sum(held.values())
    return {"map": m["map"], "svg": "".join(parts), "held": n_held, "rounds": m["rounds"],
            "note": f"{m['map'].title()}: {WHAT.get(kind, 'where it happened')}, {n_held} "
                    f"{'casts' if kind == 'cast' else 'rounds'} in the {m['rounds']} rounds counted there. Binned "
                    f"into {grid} cells across, darker = more; attack spawn at the bottom."}


def chart_of(m: dict) -> dict | None:
    """The chart for a minimap() result: its map with the most counted rounds that has a held round placed."""
    maps = [x for x in m.get("maps", []) if any(p[2] for p in x["points"])]
    return heat(maps[0], m.get("kind", "")) if maps else None


def counts(chart: dict | None) -> dict | None:
    """A chart as the proof run records it: which map and how many rounds, no cell."""
    return {k: chart[k] for k in ("map", "held", "rounds")} if chart else None


def for_card(card: dict, con=None) -> dict | None:
    """The card's chart, or None when its claim is not about utility or the Operator or nothing can be placed."""
    if not wanted(card):
        return None
    own = con is None
    con = con or engine.connect()
    try:
        m = minimap(con, card["reading"], rules=load_rules())
    finally:
        if own:
            con.close()
    return chart_of(m)
