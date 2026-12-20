"""A peek win opened by a moving shot doesn't clear a spot (PeekReplay FirstStop.cs, "won_moving"): the gate,
the review's worst spot and the e2e's check of the rule (review 1797597201)."""
from __future__ import annotations

from coach import peekreplay, peektest, review
from coach.peekreplay import WON_MOVING

RULE = (f"a win was {WON_MOVING} exactly when its first shot moved or was released under "
        f"{peektest.RELEASE_MIN_MS} ms after the stop")


def win(t: int, stop: str, ms: int | None, result: str = "won", label: str = "A") -> dict:
    """A head-first win under the limit (a release or counter stop `ms` before the shot)."""
    return {"t": t, "session": "s1", "label": label, "result": result, "won": True, "head_first": True,
            "speed": 40.0, "limit": 73.1, "moving": stop == "moving", "stop": stop, "stop_ms": ms}


def rule(reps: list[dict]) -> bool:
    return dict(peektest.stops(reps))[RULE]


def test_a_won_moving_release_is_not_head_first_in_the_gate() -> None:
    rs = [win(i, "counter", 150) for i in range(8)] + [win(8, "release", 47, WON_MOVING), win(9, "release", 120)]
    g = peekreplay.score(rs)
    assert (g["won"], g["head_first"], g["head_first_pct"], g["hit_head_pct"]) == (10, 9, 90.0, 100.0)
    assert (g["moving"], g["moving_pct"]) == (1, 10.0)  # under the limit, but a late release is a moving shot (peeklate)


def test_the_rule_on_the_rows() -> None:
    assert rule([win(1, "release", 47, WON_MOVING), win(2, "release", 80), win(3, "counter", 30)])
    assert rule([{**win(1, "moving", None, WON_MOVING), "speed": 180.0}])
    assert not rule([win(1, "release", 47)])  # too soon after the stop, yet counted as a win
    assert not rule([win(1, "release", 120, WON_MOVING)])  # a stop long enough, told moving
    assert not rule([{"result": "lost", "won": False}])  # no win to judge


def test_a_won_moving_rep_fails_its_spot_in_the_review() -> None:
    r = review.reps([win(1, "release", 47, WON_MOVING, "B"), win(2, "counter", 150, label="B"), win(3, "counter", 150)])
    assert r["worst"] == {"label": "B", "failed": 1, "of": 2} and r["results"][WON_MOVING] == 1


def test_a_late_release_counts_in_moving_pct_and_the_head_cap_like_a_moving_shot() -> None:
    """Idea 1797685314-0: stops of 16 and 35 ms at 67-70 u/s (under the limit) were 'release', not moving."""
    from coach import peeklate
    late = [win(i, "release", ms, WON_MOVING) for i, ms in enumerate((16, 35, 79))]
    ok = [win(3 + i, "counter", 150) for i in range(7)] + [win(10, "release", 80), {**win(11, "release", None), "stop_ms": None}]
    g = peekreplay.score(late + ok)
    assert (g["shots"], g["moving"], g["moving_pct"]) == (12, 3, 25.0)  # 80 ms and no stop_ms: not late
    assert g["head_first_pct"] == 59.0 and g["stops"]["release"] == 5  # over the 10 % gate: capped, as for a moving shot
    assert [peeklate.moving(r) for r in late + ok[-2:]] == [True, True, True, False, False]
    assert peeklate.moving({"moving": True}) and not peeklate.moving({"stop": "counter", "stop_ms": 5})
