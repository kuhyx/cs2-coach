"""A learn throw with the wrong click or a moved mouse is repeated (NadeDrill LearnVoid.cs, review 1797711069)."""
from __future__ import annotations

from coach import nadelearnvoid as lv


def row(label: str = "A", void: bool = False, **k: object) -> dict:
    return {"label": label, "shown": True, "view": "learn", "level": "learn", "first": True, "retest": False,
            "click": "left", "drift": [2.0, 0.0], "learn_void": void} | k


def bad(label: str = "A", **k: object) -> dict:
    return row(label, True, click="right", **k)


def test_drifted() -> None:
    assert lv.drifted(row(drift=[2.0, -32.2])) and lv.drifted(row(drift=[5.1, 0.0]))
    assert not lv.drifted(row(drift=[5.0, -5.0])) and not lv.drifted(row(drift=None)) and not lv.drifted({})


def test_each_void_throw_is_thrown_again_up_to_max_voids() -> None:
    assert lv.repeated([])
    assert lv.repeated([bad(), bad(), bad(), row(level="hints", view="hints", shown=False)])   # the third goes on
    assert lv.repeated([bad(), row()])
    assert lv.repeated([bad("A"), bad("A"), bad("A"), bad("B"), bad("B"), bad("B"), row("C")])   # the run starts again on B
    assert not lv.repeated([bad(), bad(), bad(), bad()])                  # a fourth in a row: it is a first, never thrown again
    assert not lv.repeated([bad()])                                       # nothing after it
    assert not lv.repeated([bad(), row("B")])                             # another lineup
    assert not lv.repeated([bad(), row(shown=False)])                     # not shown
    assert not lv.repeated([bad(), row(view="hints")])                    # not the exact angles
    assert not lv.repeated([bad(), row(level="hints")])                   # the level moved
    assert not lv.repeated([bad(), row(first=False)])                     # a try used
    assert not lv.repeated([bad(retest=True), row(retest=False)])         # a retest turned plain


def test_checks() -> None:
    good = [bad(drift=[2.0, 0.0]), bad(drift=[2.0, -32.2]), row()]
    assert all(ok for _, ok in lv.checks(good)[:1])
    assert "2 void" in lv.checks(good)[0][0]
    assert all(ok for _, ok in lv.checks([row(click=None, drift=[2.0, -32.2], learn_void=True), row()])[:1])   # drift alone
    assert not lv.checks([row(), row()])[0][1]                                  # none void
    assert not lv.checks([bad(shown=False), row()])[0][1]                       # a void row not shown
    assert not lv.checks([row(void=True, click=None), row()])[0][1]             # void for nothing
    assert not lv.checks(good + [row(shown=False, learn_void=True)])[0][1]      # an aimed throw voided
    assert not lv.checks([bad()])[0][1]                                         # never thrown again
    assert not lv.checks([*good, row(drift=[2.0, 20.0])])[0][1]                 # a drifted throw not void
    assert lv.checks([*good, row(drift=[6.0, 0.0], own_pic=True)])[0][1]        # his own picture's repeat (coach.nadeownpic)
