"""A voided shown throw that lands centred becomes his own picture once he repeats it (NadeDrill OwnPic.cs, review 1797771266)."""
from __future__ import annotations

from coach import nadeownpic as op

L = "A" + op.LABEL


def void(**k: object) -> dict:
    return {"label": L, "shown": True, "learn_void": True, "grade": "centred", "landed": True, "drift": [6.0, 0.0],
            "own_ang": [16.0, 100.0], "own_pic": False, "aim_ref": "book"} | k


def pic(**k: object) -> dict:
    return {"label": L, "shown": True, "learn_void": False, "landed": True, "drift": [6.0, 0.0],
            "own_ang": [16.0, 100.0], "own_pic": True, "aim_ref": "own"} | k


def later(**k: object) -> dict:
    return {"label": L, "shown": False, "landed": True, "own_ang": [16.0, 100.0], "own_pic": False, "aim_ref": "own"} | k


BOOK = {"label": "B", "aim_ref": "book", "own_pic": False}


def test_staged() -> None:
    assert op.STAGE == {"own_test": True}
    assert op.staged(void()) and not op.staged(void(drift=[2.0, 0.0])) and not op.staged(void(label="A"))


def test_near() -> None:
    assert op._near([16.0, 179.0], [18.5, -178.5]) and not op._near([16.0, 100.0], [19.5, 100.0])


def test_owned() -> None:
    assert op.owned([BOOK, void(), pic(), later()], L)
    assert not op.owned([void()], L)                                  # never repeated
    assert not op.owned([pic(), later()], L)                          # no void before it
    assert not op.owned([void(grade="edge"), pic()], L)               # not centred
    assert not op.owned([void(own_ang=None), pic()], L)               # no angles kept
    assert not op.owned([void(), pic(landed=False)], L)               # the repeat missed
    assert not op.owned([void(), pic(learn_void=True)], L)            # still void
    assert not op.owned([void(), pic(own_ang=[20.0, 100.0])], L)      # released elsewhere
    assert not op.owned([void(), pic(), later(aim_ref="book")], L)    # the book's after it


def test_lone() -> None:
    assert op.lone([void(), BOOK, pic()]) and op.lone([])
    assert not op.lone([pic()]) and not op.lone([void(own_ang=None), pic()])


def test_checks() -> None:
    other = {**void(), "label": "F" + op.LABEL}   # a learn copy never his: the book frame
    (name, ok), = op.checks([BOOK, void(), pic(), later(), other])
    assert ok and "6° drift" in name and "within 3°" in name
    assert not op.checks([BOOK, other])[0][1]                                    # none his
    assert not op.checks([void(), pic(), {**BOOK, "aim_ref": "own"}])[0][1]      # another lineup in the own frame
    assert not op.checks([BOOK, void(), pic(), later(), {**pic(), "label": "C"}])[0][1]   # a lone own picture
    assert not op.checks([void(), pic(), later(aim_ref="book")])[0][1]            # the book's after it
