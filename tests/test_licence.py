"""The GRID data licence: nothing built from the data may ever be committed."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = re.compile(r"\.(zst|jsonl|parquet|sqlite|duckdb|db)$", re.I)
ALLOWED = {"eval/hunches.jsonl"}


def tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True)
    return [p for p in out.stdout.decode("utf-8").split("\0") if p]


def test_no_data_files_are_tracked():
    bad = [p for p in tracked() if DATA_FILE.search(p) and p not in ALLOWED]
    assert bad == []


def test_nothing_under_local_data_or_the_data_repo_is_tracked():
    bad = [p for p in tracked() if p.startswith(("local_data/", "stl-hackathon-2026-grid-starter/"))
           or "/stl-hackathon-2026-grid-starter/" in p]
    assert bad == []


def test_proof_results_hold_no_round_tables():
    # Round references (series, map, round number) are fine; a dump of the round store is not.
    for p in tracked():
        if p.startswith("proof_results/") and p.endswith(".csv"):
            header = (ROOT / p).read_text(encoding="utf-8").splitlines()[0].lower()
            assert not {"loadout", "plant_x", "weapons", "agents"} & set(header.split(",")), p
