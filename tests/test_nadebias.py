"""coach.nadebias: a miss's signed error and his aim bias over his last blind misses (review
1797596074: all 3 blind misses low, 3.7°, 44.3°, 27.0°, and left, 6.3°, 9.8°, 2.1°)."""
from __future__ import annotations

from coach import nadebias as B
from coach import nadedrill as nd
from coach import nadetest


def miss(dp: float, dy: float, **k: object) -> dict:
    return {"view": "blind", "landed": False, "first": True, "dpitch": dp, "dyaw": dy} | k


REVIEW = [miss(3.7, 6.3), miss(44.3, 9.8), miss(27.0, 2.1)]


def test_the_reviews_misses_are_low_the_bigger_bias() -> None:
    assert B.line(REVIEW) == "your blind misses: 3/3 LOW (avg 25°): check the height anchor"
    assert B.line([miss(-1.0, 6.0), miss(1.0, 8.0), miss(0.0, 7.0)]) == "your blind misses: 3/3 LEFT (avg 7°): check the side anchor"
    assert B.line([miss(-30.0, -6.0), miss(-20.0, -8.0), miss(-10.0, 0.0)]) == "your blind misses: 3/3 HIGH (avg 20°): check the height anchor"
    assert B.line([miss(0.0, -6.0)] * 3) == "your blind misses: 3/3 RIGHT (avg 6°): check the side anchor"
    assert B.line(REVIEW[:2]) is None                             # under MIN
    assert B.line([miss(5.0, 0.0), miss(-5.0, 0.0), miss(5.0, 0.0)]) is None   # 2/3: under SHARE
    assert B.line([miss(5.0, 0.0)] * 7 + [miss(-5.0, 0.0)] * 3) == "your blind misses: 7/10 LOW (avg 2°): check the height anchor"


def test_misses_keep_the_last_blind_ones() -> None:
    others = [miss(9.0, 0.0, landed=True), miss(9.0, 0.0, view="hints"), miss(9.0, 0.0, shown=True),
              miss(9.0, 0.0, suspect=True), miss(9.0, 0.0, wrong_lineup="A"), miss(9.0, 0.0, dpitch=None), "junk"]
    rows = [miss(-1.0, 0.0)] * 5 + REVIEW * 4 + others
    assert B.misses(rows) == (REVIEW * 4)[-B.LAST:]


def test_score_is_in_the_drill_score() -> None:
    got = nd.score([{**r, "t": i, "stage": "aim"} for i, r in enumerate(REVIEW)])["aim_bias"]
    assert {k: got[k] for k in ("n", "dpitch", "dyaw", "low", "high", "left", "right")} \
        == {"n": 3, "dpitch": 25.0, "dyaw": 6.1, "low": 3, "high": 0, "left": 3, "right": 0}
    assert got["line"] == B.line(REVIEW) and "aimed low" in got["sign"]
    assert nd.score([miss(1.0, 1.0, landed=True)])["aim_bias"] is None


def test_staged_and_checks() -> None:
    assert [r["dpitch"] for r in B.staged()] == list(B.STAGED_DPITCH) and {r["map"] for r in B.staged()} == {"de_other"}
    shown = B.line(B.staged())
    off = miss(0.0, B.TEST_OFF, why="aim 20° more RIGHT", bias=shown, level="blind")
    good = [off, {"view": "blind", "landed": True, "dpitch": None, "dyaw": None, "bias": None},
            {"view": "hints", "landed": False, "how": "stuck", "bias": None}]
    ok = lambda rows: [c[1] for c in B.checks(rows)]
    assert ok(good) == [True, True, True]
    assert ok([{**off, "dyaw": None}, *good[1:]])[0] is False                 # a miss without its error
    assert ok([off, {**good[1], "dpitch": 1.0}, good[2]])[0] is False          # a landed one with one
    assert ok([{**off, "why": "aim 20° right"}, *good[1:]])[1] is False         # the old wording
    assert ok([{**off, "bias": None}, *good[1:]])[2] is False                  # never shown
    assert ok([*good[:2], {**good[2], "bias": shown}])[2] is False            # shown off a blind throw
    assert B.checks(good)[0] in nadetest.test_checks(good)
