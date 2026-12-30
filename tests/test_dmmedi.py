"""coach.dmmedi: a medi-shot click is no first shot and a kill never goes to the medi-shot
(idea 1798638284-2; its two cases, times in DM 12-30 session seconds)."""
from __future__ import annotations

import gzip
from pathlib import Path
from unittest import mock

from coach import dmmedi, dmopen, dmshots
from coach import inputs as IN

A = {"mode": "deathmatch"}


def post(t: float, gun: str | None = "weapon_healthshot", me: bool = True, kills: int = 0) -> dict:
    return {"t": t, "mode": "deathmatch", "me": me, "kills": kills, "rhs": 0, "gun": gun}


def press(t: float, code: str = "1") -> tuple[float, str, str]:
    return (t, "b+", code)


def key(t: float, code: str = "x") -> tuple[float, str, str]:
    return (t, "k+", code)


def test_the_click_its_post_names_0_68_s_later_is_dropped() -> None:
    events = [key(332.147), press(332.375), (332.45, "b-", "1"), press(332.9)]  # both before the post
    assert list(dmmedi.without(events, [post(333.06)])) == [key(332.147), (332.45, "b-", "1")]


def test_the_rest_of_a_click_chain_goes_until_the_post() -> None:
    events = [key(1.0), press(1.3), press(2.2), press(2.6)]  # 2.2 is over 1 s after x
    assert list(dmmedi.without(events, [post(2.4)])) == [key(1.0), press(2.6)]
    events = [key(1.0), press(1.3), key(1.5, "1"), press(2.2)]  # the rifle again before the post
    assert list(dmmedi.without(events, [post(2.4)])) == [key(1.0), key(1.5, "1"), press(2.2)]


def test_the_score_no_longer_counts_it_a_moving_shot(tmp_path: Path) -> None:
    p = tmp_path / "in.csv.gz"
    with gzip.open(p, "wt") as f:  # running on D: x, the medi-shot click, then an AK shot after switching back
        f.write("# anchor unix=100.000 xtime=0\n0,k+,d,,\n1147,k+,x,,\n1375,b+,1,,\n1450,b-,1,,\n"
                "3000,k+,1,,\n3400,b+,1,,\n")
    shots: list = []
    samples = [post(100.0, "weapon_ak47"), post(102.06), post(103.1, "weapon_ak47")]
    with mock.patch.object(IN, "no_shot_windows", return_value=[]):
        r = dmshots.first([p], [(100.0, 110.0)], samples, shots, {}, {})
    assert shots == [(103.4, "moving")] and r["first_shots"] == 1


def test_real_shots_stay() -> None:
    for events, samples in (
        ([press(1.0), key(1.8), press(3.0)], [post(2.9)]),              # an AK shot, then the heal
        ([key(1.0), key(1.2, "1"), press(1.4)], [post(2.0)]),           # back to the rifle before the click
        ([key(1.0), press(1.2, "4"), press(1.4)], [post(2.0)]),         # the same by the wheel
        ([key(1.0), press(1.2)], []),                                   # no medi-shot to draw
        ([key(1.0), press(1.2)], [post(3.3)]),                          # named over 2 s later
        ([key(1.0), press(1.2)], [post(1.1)]),                          # only a post from before the click
        ([key(1.0), press(2.1)], [post(2.5)]),                          # x over 1 s before
        ([key(1.0), press(1.2)], [post(1.5, me=False), post(1.6, None), {"t": 1.7}]),  # none of his
    ):
        assert list(dmmedi.without(events, samples)) == events


def test_the_kill_the_medi_shot_post_brings_goes_to_the_ak() -> None:
    ss = [post(627.9, "weapon_ak47"), post(628.45, kills=1)]
    assert dmopen.gun_kills(A, ss, [(627.21, "counter")]) == {"weapon_ak47": [1, 0, {"counter": 1}]}
    ss = [post(627.9, "weapon_ak47"), post(628.45), post(629.0, kills=1)]  # not stored as his last gun
    assert dmopen.gun_kills(A, ss) == {"weapon_ak47": [1, 0, {"?": 1}]}
    assert dmopen.gun_kills(A, [post(627.9), post(628.45, kills=1)]) == {"?": [1, 0, {"?": 1}]}
