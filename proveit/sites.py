"""Bomb-site centres in world coordinates (cm), one table shipped in the code.

GRID records where the spike was planted but not which site. A plant is assigned to the nearest site centre;
FIELDS.md records the method and how unambiguous the assignment is on real plants.
"""
from __future__ import annotations

import math

SITE_CENTRES: dict[str, dict[str, tuple[float, float]]] = {
    "abyss": {"A": (4300, -200), "B": (-4425, -1175)},
    "ascent": {"A": (6154, -6626), "B": (-2344, -7549)},
    "bind": {"A": (10748, 2664), "B": (11108, -4831)},
    "breeze": {"A": (4825, 6325), "B": (6450, -5650)},
    "corrode": {"A": (3458, -1825), "B": (-2717, -1175)},
    "fracture": {"A": (8126, 3374), "B": (8178, -5942)},
    "haven": {"A": (6309, -9226), "B": (1885, -9231), "C": (-2378, -9011)},
    "icebox": {"A": (-6400, 3200), "B": (1725, 2575)},
    "lotus": {"A": (7736, 5557), "B": (6368, 668), "C": (6677, -4266)},
    "pearl": {"A": (6614, 5570), "B": (5800, -2850)},
    "split": {"A": (6589, -6761), "B": (-2167, -6265)},
    "summit": {"A": (7675, 11600), "B": (8550, 1375)},
    "sunset": {"A": (1000, 3200), "B": (-600, -5850)},
}


def nearest_site(map_name: str, x: float | None, y: float | None) -> tuple[str | None, float | None]:
    """Return (site, ratio) where ratio = distance to the second-nearest centre / distance to the nearest."""
    centres = SITE_CENTRES.get((map_name or "").lower())
    if not centres or x is None or y is None:
        return None, None
    d = sorted((math.hypot(x - cx, y - cy), s) for s, (cx, cy) in centres.items())
    ratio = d[1][0] / d[0][0] if d[0][0] > 0 else float("inf")
    return d[0][1], ratio


def maps_sites() -> dict[str, list[str]]:
    return {m: sorted(c) for m, c in SITE_CENTRES.items()}
