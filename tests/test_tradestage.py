"""coach.tradestage: every rep at full speed; old slow-killer rows never count as full speed."""
from __future__ import annotations

from coach import tradedrill as T
from coach import tradestage as S

FEET = {"me": [1.0, 2.0, 3.0], "killer": [4.0, 5.0, 6.0]}


def rep(**kw: object) -> dict:
    return {"result": "traded", "traded": True, "react_s": 0.4, "saw_s": 0.1, "fight_s": 0.55} | FEET | kw


def test_old_rows_below_top_are_not_full_speed() -> None:
    rows = [rep(stage=0), rep(stage=1), rep()]
    assert S.full(rows) == rows[1:] and [S.stage(r) for r in rows] == [0, 1, 1]
    g = T.score([r | {"t": 1.0} for r in [rep(stage=0), rep(stage=1), rep(traded=False, result="lost")]]
                + [{"event": "timeup"}])
    assert (g["reps"], g["traded"], g["full_reps"], g["traded_pct"]) == (3, 1, 2, 50.0)


def test_checks() -> None:
    ok = [(S.FULL, True), (S.FEET, True)]
    assert S.checks([rep(), rep(fight_s=1.9)], 0.4) == ok
    assert S.checks([rep(fight_s=None), rep()], 0.4) == ok
    for bad in ([rep(react_s=1.0)], [rep(stage=1)], [rep(fight_s=1.2)], [rep(fight_s=None)], [rep(saw_s=None)], []):
        assert S.checks(bad, 0.4)[0] == (S.FULL, False), bad
    assert S.checks([rep(me=None)], 0.4)[1] == (S.FEET, False)
