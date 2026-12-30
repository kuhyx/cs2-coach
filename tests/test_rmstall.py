"""coach.rmstall: 15 sprays on one rung with no clear suggest one bullet time down."""
from __future__ import annotations

from test_rmladder import SPRAY, row

from coach import rmladder as R
from coach import rmnow as N
from coach import rmstall as S

PLAN = {"drills": [SPRAY]}
M4S = {"m4a1": 18, "m4a1_silencer": 18}   # both through 50%: the AK's rungs come first


def spray(gun: str, bt: int, hit: int, hold: float | None = 3.0) -> dict:
    return row(gun, bt, hit, 30) | {"hold_s": hold}


def test_below() -> None:
    assert [S.below(b) for b in R.BTS] == [None, 10, 25, 50, 75]


def test_fifteen_misses_on_the_rung_step_down_and_a_clean_one_there_comes_back() -> None:
    miss = [spray("ak47", 50, 28) for _ in range(S.STALL - 1)]
    off = [spray("ak47", 50, 28, 0.6), spray("ak47", 50, 28, None), spray("ak47", 75, 28), spray("m4a1", 50, 28)]
    # short holds, unread, another bullet time, another gun
    w = R.walk([spray("ak47", 50, 30)] + off + miss, M4S | {"ak47": 12})
    assert (w["ladder"]["ak47"], w["stuck"]) == (13, None)  # the clear at rung 12 started rung 13's count: 14 misses
    w = R.walk(miss + [spray("ak47", 50, 28)], M4S | {"ak47": 13})
    assert w["stuck"] == {"rung": "AK-47 50% mode 3, dot 3, impacts off", "sprays": 15, "bt": 25}
    assert N.live({"drill": "spray", "evidence": {"log": w}}, PLAN)["rung"] == "Stuck: 25%"
    low = [spray("ak47", 25, 27), spray("ak47", 10, 27)]
    w = R.walk(miss + [spray("ak47", 50, 28)] + low, M4S | {"ak47": 13})
    assert [x["ladder"] for x in low] == [True, False]  # practising where the line says counts as ladder minutes
    assert (w["ladder"]["ak47"], w["stuck"]["bt"]) == (13, 25)  # the pointer never moves back; 25% clears nothing
    w = R.walk(miss + [spray("ak47", 50, 28), spray("ak47", 25, 30)], M4S | {"ak47": 13})
    assert (w["ladder"]["ak47"], w["stuck"]) == (13, None)  # a clean one there: back to the rung
    assert N.live({"drill": "spray", "evidence": {"log": w}}, PLAN)["rung"] == "AK 50%: mode 3, dot 3, impacts off."


def test_clean_sprays_at_one_setting_are_no_stall() -> None:
    """kuhy's session of 2026-12-30: 34 of 56 clean at 50%, and the app said "Stuck: 25%"."""
    rs = [spray("ak47", 50, 30 if i % 3 else 28) for i in range(60)]
    assert R.walk(rs, M4S | {"ak47": 12})["stuck"] is None
    miss = [spray("ak47", 50, 28) for _ in range(S.STALL)]
    assert R.walk(miss + [spray("ak47", 50, 30)], M4S | {"ak47": 13})["stuck"] is None  # a clean one on the rung ends it


def test_the_lowest_bullet_time_keeps_its_rung_and_a_finished_ladder_never_stalls() -> None:
    w = R.walk([spray("ak47", 10, 28) for _ in range(20)], M4S | {"ak47": 0})
    assert w["stuck"] is None
    full = dict.fromkeys(("ak47", "m4a1", "m4a1_silencer"), 60)
    assert R.walk([spray("ak47", 100, 28) for _ in range(20)], full)["stuck"] is None
