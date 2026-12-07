import re

from proveit.config import ROOT
from proveit.store.derive import TEAM_MAPS, TEAM_ROUNDS


def columns(ddl: str) -> list[str]:
    body = ddl[ddl.index("(") + 1:ddl.rindex(")")]
    return [c.split()[0] for c in body.split(",")]


def test_fields_md_documents_every_column():
    doc = (ROOT / "FIELDS.md").read_text(encoding="utf-8")
    named = set(re.findall(r"`([a-z_]+)`", doc))
    missing = [c for c in columns(TEAM_ROUNDS) + columns(TEAM_MAPS) if c not in named]
    assert not missing, missing


def test_fields_check_sql_uses_the_check_series():
    sql = (ROOT / "fields_check.sql").read_text(encoding="utf-8")
    assert "'2972913'" in sql
    assert not re.search(r"^\s*(DELETE|DROP|INSERT|UPDATE|CREATE)\b", sql, re.I | re.M)
