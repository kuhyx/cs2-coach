"""A knife-edge lineup leaves the session that finds it (NadeDrill BadLineup.cs, review 1798458821)."""
from __future__ import annotations

from coach import nadebad as nb, nadescore

LABEL = "A" + nb.BAD


def row(**k: object) -> dict:
    return {"session": "s", "label": LABEL, "landed": False, "result": "missed", "aim_01": [0.1, 0.0], "stand_off": [0.5, 0.3],
            "why": "", "knife_edge": False, "dropped": False} | k


LAND = row(landed=True, result="landed", why=None)
KNIFE = row(knife_edge=True)
GOOD = [LAND, KNIFE, row(label="B"), KNIFE | {"dropped": True}, row(label="B")]


def ok(rows: list[dict]) -> bool:
    (_, x), = nb.checks(rows)
    return x


def test_the_second_knife_edge_miss_is_the_last_throw():
    assert ok(GOOD)
    assert not ok([])                                            # the staged copy never came
    assert not ok(GOOD[:4] + [row()])                            # it came back
    assert not ok([LAND, KNIFE, KNIFE])                          # it stayed on
    assert not ok([LAND, KNIFE | {"dropped": True}])             # one is not enough
    assert not ok([*GOOD, LAND | {"label": "C", "dropped": True}])   # never on a landing


def test_near_misses_before_the_first_landing_count_but_a_landing_drops_nothing():
    """Apartments Window and Banana of his sessions: tagged by the landing, dropped at the next knife-edge miss."""
    rows = [row(), row(), LAND, LAND, KNIFE | {"dropped": True}]
    assert ok(rows)
    assert not ok(rows[:2] + [LAND | {"dropped": True}])


def test_stage_is_a_copy_in_no_set_at_learn():
    assert nb.stage([{"label": "A", "set": {}, "recall": 1, "recall_n": 2, "nade": "smokegrenade"}, {"label": "B"}]) == \
        [{"label": LABEL, "nade": "smokegrenade", "stage": "learn"}]
    assert nb.stage([]) == []


def test_a_dropped_lineups_missed_first_throw_is_no_failed_one():
    miss, hit = row(first=True, stage="aim"), LAND | {"first": True, "stage": "aim"}
    other = row(first=True, stage="aim", label="B")
    old = row(first=True, stage="aim", session="earlier")
    reps = [miss, hit, other, old, KNIFE | {"dropped": True}]
    assert nb.kept(reps, reps[:4]) == [hit, other, old]
    assert nadescore.firsts(reps, [miss, hit, other])["firsts"] == "tests 1/2, all firsts 1/2"
    assert nadescore.firsts(reps[:4], [miss, hit, other])["firsts"] == "tests 1/3, all firsts 1/3"   # not dropped
    assert nb.kept([{"landed": False}], [{"landed": False}]) == [{"landed": False}]                 # rows from before the field
