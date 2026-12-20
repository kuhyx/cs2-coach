"""coach.nadeaim: his aim on landed throws against his misses, the plugin's SAME MISS line (review
1797683317: spot 3 missed 4 times at about 1174, 1190, 110 to 115 u off, aim 0.2° and 0.1° off)."""
from __future__ import annotations

from coach import nadeaim as A
from coach import nadereview


def row(result: str, land: list | None, dp: float | None = 0.0, dy: float | None = 0.0, **k: object) -> dict:
    return {"session": "s1", "label": "Long", "result": result, "landed": result == "landed", "land": land,
            "dpitch": dp, "dyaw": dy} | k


MISS = [1173.9, 1190.4, 2.3]
LANDS = [row("landed", [1270.0, 1137.0, 1.4], -0.1, 0.0), row("landed", [1271.0, 1138.0, 1.4], 0.3, 0.1)]


def test_num_and_advice() -> None:
    assert (A.num(0.04), A.num(0.2), A.num(-0.1)) == ("0.0", "+0.2", "-0.1")
    assert A.advice([], (0.2, 0.1)) == A.NO_LAND
    land = [(-0.1, 0.0), (0.3, 0.1)]
    # inside both ranges: the axis furthest from the middle, a hair
    assert A.advice(land, (0.2, 0.1)) == "your landed throws: pitch -0.1 to +0.3, this one +0.2: a hair HIGHER"   # the review's
    assert A.advice(land, (0.1, 0.05)) == "your landed throws: pitch -0.1 to +0.3, this one +0.1: the same aim: change it a hair, not the jump"
    assert A.advice(land, (-0.1, 0.05)) == "your landed throws: pitch -0.1 to +0.3, this one -0.1: a hair LOWER"
    assert A.advice([(-0.1, 0.0), (0.5, 0.0)], (0.5, 0.0)) == "your landed throws: pitch -0.1 to +0.5, this one +0.5: a hair HIGHER"
    assert A.advice([(0.0, -0.4), (0.0, 0.4)], (0.0, -0.3)) == "your landed throws: yaw -0.4 to +0.4, this one -0.3: a hair more LEFT"
    # out of a range: by how much, the bigger one
    assert A.advice(land, (0.7, 0.2)) == "your landed throws: pitch -0.1 to +0.3, this one +0.7: 0.4° HIGHER"
    assert A.advice(land, (-0.2, -0.5)) == "your landed throws: yaw 0.0 to +0.1, this one -0.5: 0.5° more LEFT"
    assert A.advice(land, (0.0, 0.4)) == "your landed throws: yaw 0.0 to +0.1, this one +0.4: 0.3° more RIGHT"
    assert A.advice(land, (-0.4, 0.0)) == "your landed throws: pitch -0.1 to +0.3, this one -0.4: 0.3° LOWER"
    assert A.advice([(0.0, 0.0)], (0.5, 0.9)) == "your landed throws: yaw 0.0 to 0.0, this one +0.9: 0.9° more RIGHT"


def test_expected_follows_the_session_and_lineup() -> None:
    near = [MISS[0] + 4.2, MISS[1] - 1.8, 2.2]
    rows = [row("missed", MISS, 0.2, 0.1), *LANDS, row("missed", near, 0.2, 0.2),
            row("missed", MISS, None, None), row("bounced", MISS), row("missed", MISS, label="Other"),
            row("missed", MISS, session="s2"), row("missed", [0.0, 0.0, 0.0]), row("missed", None, how="stuck")]
    got = A.expected(rows)
    assert got[:3] == [None, None, None]
    assert got[3] == ("SAME MISS AGAIN (2x)", A.advice([(-0.1, 0.0), (0.3, 0.1)], (0.2, 0.2)))
    assert got[4] == ("SAME MISS AGAIN (3x)", None)   # no aim: no second line
    assert got[5:] == [None] * 5   # bounced, another lineup, another session, far off, stuck


def test_ranges_landed_next_to_missed() -> None:
    rows = [*LANDS, row("missed", MISS, 0.2, 0.1), row("wrong_lineup", MISS, 2.0, -1.0), row("landed", MISS, None, None),
            row("missed", None, 0.0, 0.0, how="stuck"), row("missed", MISS, 5.0, 5.0, label="Other"), {"event": "complete"}, "junk"]
    assert A.ranges(rows) == {"Long": {"landed": {"n": 2, "pitch": [-0.1, 0.3], "yaw": [0.0, 0.1]},
                                       "missed": {"n": 2, "pitch": [0.2, 2.0], "yaw": [-1.0, 0.1]}},
                              "Other": {"landed": None, "missed": {"n": 1, "pitch": [5.0, 5.0], "yaw": [5.0, 5.0]}}}
    assert nadereview.throws([{**r, "spot": 3} for r in rows if isinstance(r, dict) and "result" in r])["aim_ranges"] == A.ranges(rows)


def test_checks() -> None:
    first = row("missed", MISS, 0.0, 20.0)
    again = row("missed", MISS, 0.0, 20.0, same_miss="SAME MISS AGAIN (2x): short\n" + A.advice([(-0.1, 0.0), (0.3, 0.1)], (0.0, 20.0)))
    stuck = row("missed", None, None, None, how="stuck")
    good = [*LANDS, first, again, stuck]
    ok = lambda rows: [c[1] for c in A.checks(rows)[:2]]
    assert ok(good) == [True, True]
    assert ok([{**LANDS[0], "dpitch": None}, *good[1:]])[0] is False      # a landed one without its aim
    assert ok([*good[:-1], {**stuck, "dyaw": 1.0}])[0] is False           # a stuck one with one
    assert ok([first, again])[0] is False                                 # nothing landed
    assert ok([*LANDS, first, {**again, "same_miss": None}])[1] is False  # not said
    assert ok([*LANDS, {**first, "same_miss": "SAME MISS AGAIN (2x)"}, again])[1] is False   # said on the first
    assert ok([*LANDS, first, {**again, "same_miss": "SAME MISS AGAIN (2x): short\nyour landed throws: x"}])[1] is False
    assert ok([*LANDS, first, {**again, "same_miss": 3}])[1] is False
    bare = row("missed", MISS, None, None, same_miss="SAME MISS AGAIN (2x)")   # no aim: the first line is enough
    assert ok([*LANDS, first, bare])[1] is True
    assert ok(LANDS)[1] is False   # none repeated


def test_checks_a_spot_moved_on_keeps_its_own_lineup() -> None:
    """e2e 2026-12-19: the plugin filed a throw under the next spot once Record had moved on (Current),
    so the near-miss spot's misses said the landed range of the spot before it, and its last miss none."""
    prev = row("landed", [1270.0, 1137.0, 1.4], 0.0, 0.0, label="Never")
    misses = [row("missed", MISS, 0.0, 0.0, label="Near") for _ in range(5)]
    said = [None] + [f"SAME MISS AGAIN ({n}x): long-right\n{A.NO_LAND}" for n in range(2, 6)]
    good = [prev, *({**m, "same_miss": s} for m, s in zip(misses, said))]
    assert [c[1] for c in A.checks(good)[:2]] == [True, True]
    bad = [*good[:-1], {**good[-1], "same_miss": None}]   # its last miss filed under the next spot
    assert A.checks(bad)[1][1] is False
    other = A.advice([(0.0, 0.0)], (0.0, 0.0))   # the spot before's landed aim
    assert A.checks([prev, good[1], *({**r, "same_miss": r["same_miss"].replace(A.NO_LAND, other)} for r in good[2:])])[1][1] is False
