"""The only place thresholds come from: the ```toml block in rules.md."""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .config import RULES_PATH


@dataclass(frozen=True)
class Rules:
    sample_floor: int
    z: float
    recent_days: int
    eco_max: int
    semi_eco_max: int
    full_min: int
    quantifiers: dict[str, float]
    half_length: int
    pistol_in_half: int
    post_pistol_in_half: int
    bonus_in_half: int
    fast_plant_max_s: float
    late_plant_min_s: float
    early_cast_s: float
    pool: dict[str, int]
    raw: dict

    def buy_type(self, loadout: float | None) -> str | None:
        if loadout is None:
            return None
        if loadout < self.eco_max:
            return "eco"
        if loadout < self.semi_eco_max:
            return "semi-eco"
        if loadout < self.full_min:
            return "semi-buy"
        return "full"

    def round_in_half(self, round_num: int) -> int | None:
        """1-based position inside a regulation half; None for overtime."""
        if round_num > 2 * self.half_length:
            return None
        return (round_num - 1) % self.half_length + 1

    def map_can_end(self, a: int, b: int) -> bool:
        """Could a map finish a-b? First to half_length + 1 with a two-round lead, or a two-round overtime margin."""
        hi, lo, need = max(a, b), min(a, b), self.half_length + 1
        return (hi == need and lo <= need - 2) or (lo >= need - 1 and hi == lo + 2)

    def round_type(self, round_num: int) -> str:
        pos = self.round_in_half(round_num)
        if pos is None:
            return "overtime"
        if pos == self.pistol_in_half:
            return "pistol"
        if pos == self.post_pistol_in_half:
            return "post-pistol"
        if pos == self.bonus_in_half:
            return "bonus"
        return "regular"


def parse_rules_text(text: str) -> Rules:
    m = re.search(r"```toml\s*\n(.*?)```", text, re.S)
    if not m:
        raise ValueError("rules.md has no ```toml block")
    d = tomllib.loads(m.group(1))
    return Rules(
        sample_floor=int(d["sample_floor"]),
        z=float(d["interval_z"]),
        recent_days=int(d["recent_days"]),
        eco_max=int(d["buy"]["eco_max"]),
        semi_eco_max=int(d["buy"]["semi_eco_max"]),
        full_min=int(d["buy"]["full_min"]),
        quantifiers={k: float(v) for k, v in d["quantifiers"].items()},
        half_length=int(d["rounds"]["half_length"]),
        pistol_in_half=int(d["rounds"]["pistol_in_half"]),
        post_pistol_in_half=int(d["rounds"]["post_pistol_in_half"]),
        bonus_in_half=int(d["rounds"]["bonus_in_half"]),
        fast_plant_max_s=float(d["time"]["fast_plant_max_s"]),
        late_plant_min_s=float(d["time"]["late_plant_min_s"]),
        early_cast_s=float(d["time"]["early_cast_s"]),
        pool={"min_games": int(d["pool"]["min_games"])},
        raw=d,
    )


@lru_cache(maxsize=4)
def load_rules(path: Path = RULES_PATH) -> Rules:
    return parse_rules_text(Path(path).read_text(encoding="utf-8"))
