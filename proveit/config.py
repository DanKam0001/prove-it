"""Paths. Data stays outside the repo; everything built from it lives in local_data/ (gitignored)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("STL_DATA_DIR", str(ROOT.parent / "stl-hackathon-2026-grid-starter")))
LOCAL_DIR = ROOT / "local_data"
DB_PATH = Path(os.environ.get("PROVEIT_DB", str(LOCAL_DIR / "rounds.sqlite")))
PROOF_DIR = ROOT / "proof_results"
QUERIES_DIR = ROOT / "queries"
TASKS_DIR = ROOT / "tasks"
RULES_PATH = ROOT / "rules.md"
RUNS_DIR = ROOT / "runs"
SQL_TIME_LIMIT_S = float(os.environ.get("PROVEIT_SQL_TIME_LIMIT_S", "10"))
