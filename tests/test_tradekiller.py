"""The killer waits his react time after he saw him (review 1797711430): coach.tradekiller."""
from __future__ import annotations

from coach import tradekiller as K
from coach import tradedrill, tradeseen


def row(**kw: object) -> dict:
    return {"saw_s": 0.5, "killer_first_shot_s": 1.0} | kw


def test_waited() -> None:
    assert K.waited(row()) and K.waited(row(killer_first_shot_s=0.86)) and K.waited(row(killer_first_shot_s=None))
    for bad in ({"killer_first_shot_s": 0.6}, {"saw_s": None}, {"saw_s": True}):  # 0.1 s after saw_s, no sight
        assert not K.waited(row(**bad)), bad


def test_checks() -> None:
    assert K.checks([row(), row(killer_first_shot_s=None)]) == [(K.CHECK, True)]
    assert K.checks([row(killer_first_shot_s=0.6)]) == [(K.CHECK, False)]
    assert K.checks([row(killer_first_shot_s=None)]) == [(K.CHECK, False)]  # no shot seen
    assert K.checks([{"saw_s": 0.5}]) == [(K.CHECK, False)]  # field not logged
    assert K.checks([row(killer_first_shot_s="x")]) == [(K.CHECK, False)]
    assert K.checks([]) == [(K.CHECK, False)]
    assert tradeseen.REACT_S == tradedrill.REACT_S
