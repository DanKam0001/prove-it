"""The CI gate: a parse or stamp score below the committed one fails the eval."""
from proveit import eval as ev


def scores(lines_right, agree):
    per = {"parse": {"lines_right": lines_right, "readings_matched": 10}, "stamp": {"agree": agree}}
    return {part: {s: dict(per[part]) for s in (*ev.SOURCES, "all")} for part in ("parse", "stamp")}


def test_same_or_better_passes():
    assert ev.worse_than(scores(9, 8), scores(9, 8)) == []
    assert ev.worse_than(scores(10, 9), scores(9, 8)) == []


def test_a_flipped_label_fails():
    drops = ev.worse_than(scores(9, 7), scores(9, 8))
    assert "all stamp agree: 7 < 8" in drops and len(drops) == 3
