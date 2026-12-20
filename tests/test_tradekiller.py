"""The slow killer waits his react time after he saw him (review 1797711430): coach.tradekiller."""
from __future__ import annotations

from coach import tradekiller as K
from coach import tradesight


def row(**kw: object) -> dict:
    return {"stage": 0, "saw_s": 0.5, "killer_first_shot_s": 1.6} | kw


def test_waited() -> None:
    assert K.waited(row()) and K.waited(row(killer_first_shot_s=1.46)) and K.waited(row(killer_first_shot_s=None))
    assert K.waited(row(stage=1, killer_first_shot_s=0.6))  # full speed: not this rule
    for bad in ({"killer_first_shot_s": 0.87}, {"saw_s": None}, {"saw_s": True}):  # 0.37 s after saw_s, no sight
        assert not K.waited(row(**bad)), bad


def test_checks() -> None:
    assert K.checks([row(), row(stage=1, killer_first_shot_s=None)]) == [(K.CHECK, True)]
    assert K.checks([row(killer_first_shot_s=0.87)]) == [(K.CHECK, False)]
    assert K.checks([row(killer_first_shot_s=None)]) == [(K.CHECK, False)]  # no stage 0 shot seen
    assert K.checks([row(stage=1)]) == [(K.CHECK, False)]
    assert K.checks([{"stage": 0, "saw_s": 0.5}]) == [(K.CHECK, False)]  # field not logged
    assert K.checks([row(killer_first_shot_s="x")]) == [(K.CHECK, False)]
    assert K.checks([]) == [(K.CHECK, False)]
    assert K.SLOW_REACT_S == tradesight.SLOW_REACT_S
