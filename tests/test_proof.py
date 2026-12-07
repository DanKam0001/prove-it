"""The proof files hold counts and round references, never a round table."""
import synth
from proveit import engine, proof
from proveit.rules import load_rules


def test_store_counts_and_integrity(tmp_path):
    con = engine.connect(synth.build(tmp_path / "rounds.sqlite"))
    try:
        scale, integ = proof.data_scale(con), proof.integrity(con)
    finally:
        con.close()
    assert scale["team_rounds"] == 2 * scale["rounds_counted"] > 0
    assert sum(d["rounds"] for d in scale["leagues"].values()) == scale["rounds_counted"]
    assert {k: v["rows"] for k, v in integ["checks"].items()} == dict.fromkeys(proof.INTEGRITY, 0)
    casts = scale["ability_casts"]
    assert casts["kept"] > 0 and casts["ids_not_in_abilities_py"] == [] and casts["t_s"]["min"] <= casts["t_s"]["max"]


def test_rules_in_force_come_from_rules_md():
    r = proof.rules_in_force()
    assert r["interval_level"] == 0.9 and r["sample_floor"] == load_rules().sample_floor
    assert r["wilson_lo_20_of_20"] == 0.881  # the bound rules.md quotes for "always"


def test_cards_keep_round_references_only():
    row = {"series_id": "s1", "game_id": "g1", "played_on": "2025-01-01", "map": "haven", "round_num": 3,
           "site": "B", "buy": "full", "won": 1, "hit": 1, "opponent": "Bravo"}
    out = proof._card({"id": "c", "line": "Alpha go B", "stamp": "SUPPORTED", "x": 1, "n": 1, "reading": {},
                       "rounds": [row]})
    assert out["counted"] == [{"series_id": "s1", "map": "haven", "round": 3, "hit": True}]
    assert "rounds" not in out and out["counted_hits"] == 1
