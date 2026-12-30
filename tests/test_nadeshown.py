"""After a missed shown throw the marks, not a blind try (NadeDrill ShownMiss.cs, review 1798456040)."""
from __future__ import annotations

from coach import nadelearnvoid, nadeshown, nadetest


def row(label: str = "A", landed: bool = True, view: str = "blind", **k: object) -> dict:
    return {"label": label, "landed": landed, "view": view, "level": view, "shown": False, "retest": False} | k


def shown(label: str = "A", landed: bool = False, **k: object) -> dict:
    return row(label, landed, "learn", level="blind", shown=True) | k


MISS = [shown(), row(view="hints")]
LAND = [shown("B", True), row("B", False)]


def oks(rows: list[dict]) -> list[bool]:
    return [ok for _, ok in nadeshown.checks(rows)]


def test_a_miss_gets_the_marks_a_landing_the_blind_try():
    assert oks(MISS + LAND) == [True, True]
    assert oks([]) == [False, False]                                       # nothing shown, nothing proven
    assert oks([shown(), row(landed=False), *LAND]) == [False, True]       # Inside Connector on 2026-12-28
    assert oks([*MISS, shown("B", True), row("B", view="hints")]) == [True, False]
    assert oks([*MISS, shown("C"), shown("C"), *LAND]) == [False, True]    # shown again, not void


def test_void_repeats_and_retests_are_not_judged():
    void = [shown("C", learn_void=True), shown("C", learn_void=True), shown("C", learn_void=True)]
    assert len(nadeshown.after([*void, row("C", view="hints")])) == 1      # the third went on: like any shown miss
    assert oks([*MISS, *LAND, *void, row("C", view="hints")]) == [True, True]
    assert oks([*MISS, *LAND, *void, row("C")]) == [False, True]
    assert nadeshown.after([shown(retest=True), row()]) == []              # a comeback has its own rungs
    assert nadeshown.after([shown(), row(retest=True)]) == nadeshown.after([shown(), row("B")]) == []   # its tries were up


def test_part_of_the_learn_checks():
    names = [n for n, _ in nadelearnvoid.checks(MISS + LAND)]
    assert [n for n, _ in nadeshown.checks(MISS + LAND)] == names[-2:]


def test_a_retest_after_the_pass_is_not_judged_by_its_stage_on_load():
    """The self flash copy now passes on its whole ladder; its retest came right after, at "aim" (e2e 2026-12-30)."""
    ladder = [shown("A" + nadetest.NEVER, stage="learn", first=True), row("A" + nadetest.NEVER, stage="learn", view="hints")]

    def ok(*more: dict) -> bool:
        return next(ok for name, ok in nadetest.test_checks([*ladder, *more]) if "at learn on load" in name)
    assert ok() and ok(row("A" + nadetest.NEVER, stage="aim", retest=True))
    assert not ok(row("A" + nadetest.NEVER, stage="aim")) and not ok(row("B", stage="learn"))
