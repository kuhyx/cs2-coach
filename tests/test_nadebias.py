"""coach.nadebias: a miss's signed error and his aim bias over his last small blind misses (review
1797596074: all 3 blind misses low, 3.7°, 44.3°, 27.0°; review 1797683317: "3/4 HIGH (avg 5°)"
over misses of 15 high, 15 high, 10 low and 12 low, from 4 lineups)."""
from __future__ import annotations

from coach import nadebias as B
from coach import nadedrill as nd
from coach import nadetest


def miss(dp: float, dy: float, label: str = "a", **k: object) -> dict:
    return {"map": "de_dust2", "label": label, "view": "blind", "landed": False, "first": True, "dpitch": dp, "dyaw": dy} | k


SMALL = [miss(3.7, 1.3, "a"), miss(4.3, 0.8, "b"), miss(2.0, 2.1, "c")]
REVIEW = [miss(-14.7, -12.9, "1"), miss(-14.8, -2.5, "2"), miss(-1.4, 6.9, "2"), miss(9.6, -2.9, "3"), miss(11.6, 12.7, "4")]


def test_small_misses_from_lineups_make_the_line() -> None:
    assert B.line(SMALL) == "c + 2 more: 3 misses LOW (avg 3°): check the height anchor"
    assert B.line([miss(-1.0, 4.0, "a"), miss(1.0, 5.0, "b"), miss(0.0, 5.5, "a")]) \
        == "a + 1 more: 3 misses LEFT (avg 5°): check the side anchor"
    assert B.line([miss(-3.0, -2.0, "a"), miss(-5.0, -1.0, "b"), miss(-1.0, 0.0, "c")]) \
        == "c + 2 more: 3 misses HIGH (avg 3°): check the height anchor"
    assert B.line([miss(0.0, -4.0, "a"), miss(0.0, -4.0, "b"), miss(0.0, -4.0, "a")]) \
        == "a + 1 more: 3 misses RIGHT (avg 4°): check the side anchor"
    assert B.line(SMALL[:2]) is None                                            # under MIN
    assert B.line([miss(3.0, 0.0, "a"), miss(-3.0, 0.0, "b"), miss(3.0, 0.0, "c")]) is None   # 2/3: under SHARE
    assert B.line([miss(3.0, 0.0, "a")] * 3) is None                            # one lineup only
    many = [miss(3.0, 0.0, "a"), miss(3.0, 0.0, "b")] * 4
    assert B.line(many[:6] + [miss(-3.0, 0.0, "c")] * 2) == "b + 1 more: 6 misses LOW (avg 2°): check the height anchor"
    assert B.line(many[:5] + [miss(-3.0, 0.0, "c")] * 2) is None               # 5/7: under 75 %


def test_the_reviews_big_misses_are_no_bias() -> None:
    assert B.misses(REVIEW) == [] and B.line(REVIEW) is None                   # all 7° or more off
    assert B.line(REVIEW + SMALL) == B.line(SMALL)                             # the big ones don't count
    assert not B.small(miss(6.0, 0.0)) and B.small(miss(5.9, 0.0)) and not B.small({**SMALL[0], "landed": True})


def test_a_big_miss_is_a_new_picture_until_it_lands() -> None:
    k = ("de_dust2", "4")
    assert B.new(REVIEW, k) and not B.new(REVIEW, ("de_dust2", "x"))
    assert not B.new(REVIEW + [miss(1.0, 1.0, "4")], k)                      # its last miss was small
    assert not B.new(REVIEW + [miss(0.0, 0.0, "4", landed=True, dpitch=None, dyaw=None)], k)   # landed since
    assert not B.new(REVIEW + [miss(0.0, 0.0, "4", landed=True, dpitch=None, dyaw=None)], k)
    assert B.new([miss(12.0, 0.0, "4", map="de_dust2"), miss(1.0, 0.0, "4", map="de_mirage")], k)   # per map


def test_blind_keeps_the_blind_throws() -> None:
    others = [miss(9.0, 0.0, view="hints"), miss(9.0, 0.0, shown=True), miss(9.0, 0.0, suspect=True),
              miss(9.0, 0.0, wrong_lineup="A"), miss(9.0, 0.0, dpitch=None), miss(9.0, 0.0, landed=None), "junk"]
    landed = miss(0.0, 0.0, landed=True, dpitch=None, dyaw=None)
    assert B.blind(SMALL + others + [landed]) == SMALL + [landed]
    assert B.misses(SMALL * 5) == (SMALL * 5)[-B.LAST:]


def test_score_is_in_the_drill_score() -> None:
    got = nd.score([{**r, "t": i, "stage": "aim"} for i, r in enumerate(SMALL + REVIEW + [miss(-1.0, 1.0, "d")])])["aim_bias"]
    assert {k: got[k] for k in ("n", "big", "dpitch", "dyaw", "low", "high", "left", "right")} \
        == {"n": 4, "big": 5, "dpitch": 2.2, "dyaw": 1.3, "low": 3, "high": 1, "left": 4, "right": 0}
    assert got["line"] == "c + 2 more: 3 misses LOW (avg 2°): check the height anchor" and "aimed low" in got["sign"]   # 75 %: enough
    assert nd.score([{**r, "t": i, "stage": "aim"} for i, r in enumerate(SMALL)])["aim_bias"]["line"] == B.line(SMALL)
    assert nd.score([{**REVIEW[0], "t": 0, "stage": "aim"}])["aim_bias"] == {"n": 0, "big": 1, "line": None}
    assert nd.score([miss(1.0, 1.0, landed=True)])["aim_bias"] is None


def test_staged_and_checks() -> None:
    st = B.staged("de_dust2", "x")
    assert [r["dpitch"] for r in st[:-1]] == list(B.STAGED_DPITCH) and {r["map"] for r in st[:-1]} == {"de_other"}
    assert B.new(st, ("de_dust2", "x")) and B.line(st) == B.line(st[:-1]) is not None
    shown = B.line(st)
    off = miss(0.0, B.TEST_OFF, why="aim 20° more RIGHT", bias=B.FRESH, level="blind")
    off = {**off, "nade": B.STAGED_NADE}   # a smoke, as the staged misses (coach.nadebiasclass)
    good = [off, {"view": "blind", "landed": True, "dpitch": None, "dyaw": None, "bias": shown, "nade": B.STAGED_NADE},
            {"view": "hints", "landed": False, "how": "stuck", "bias": None}]
    ok = lambda rows: [c[1] for c in B.checks(rows)]
    assert ok(good) == [True, True, True, True, True]
    flash = {**good[1], "nade": "flashbang", "bias": f"From your SMOKES: {shown}"}   # another grenade borrows the smokes' line
    assert ok([off, flash, good[2]]) == [True, True, True, True, True]
    assert ok([off, {**flash, "bias": shown}, good[2]])[4] is False   # without the prefix
    assert ok([{**off, "dyaw": None}, *good[1:]])[0] is False                 # a miss without its error
    assert ok([off, {**good[1], "dpitch": 1.0}, good[2]])[0] is True           # a landed one logs it too (coach.nadeaim)
    assert ok([off, good[1], {**good[2], "dpitch": 1.0}])[0] is False          # a stuck one with one
    assert ok([{**off, "why": "aim 20° right"}, *good[1:]])[1] is False         # the old wording
    assert ok([off, {**good[1], "bias": None}, good[2]])[2] is False          # never shown
    assert ok([*good[:2], {**good[2], "bias": shown}])[2] is False            # shown off a blind throw
    assert ok([{**off, "bias": None}, *good[1:]])[3] is False                 # no new picture
    assert ok([*good, {**off, "first": False}])[3] is False                    # on a later try
    assert B.checks(good)[0] in nadetest.test_checks(good)
    assert ok([off, {**good[1], "bias": "your blind misses: 3/3 LOW (avg 4°): check the height anchor"}, good[2]])[4] is False   # the old line
    assert ok([good[2]])[4] is False                                           # no blind throw
