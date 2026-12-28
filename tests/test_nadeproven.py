"""The learn mark moves to his proven aim when it differs from the book (NadeDrill Proven.cs, review 1797862708)."""
from __future__ import annotations

from coach import nadeproven as pv

S, L = "1797862701-de_dust2", "T Molotov to Clear Close Mid Corners (stand still, left click)"


def row(result: str | None, grade: str | None, dp: float | None, dy: float | None, **k: object) -> dict:
    return {"session": S, "label": L, "result": result, "grade": grade, "dpitch": dp, "dyaw": dy, "rush": False, "placed": {"body": 0.0}} | k


# His Close Mid rows of session 1797862701, in order (view: blind, learn x3, hints, learn x3, hints x2, fade x2, blind x3).
REAL = [row("missed", None, 1.2, 75.8), row("missed", None, -19.6, 2.2), row("missed", None, 22.6, -13.1),
        row("landed", "centred", -5.3, -7.6), row("missed", None, -28.7, -20.2), row("landed", "edge", -9.5, -15),
        row("missed", None, -13.9, -19), row("missed", None, -16.6, -24),
        row("landed", "centred", -7.5, 9.1), row("landed", "centred", -7.4, 8.8), row("landed", "centred", -7.2, 8.9),
        row("landed", "centred", -7.6, 9), row("landed", "centred", -7.4, 9), row("landed", "centred", -7.5, 8.7),
        row("landed", "centred", -7.3, 9.1)]


def test_centre() -> None:
    m = pv.centre([[-7.5, 9.1], [-7.4, 8.8], [-7.2, 8.9], [-7.6, 9], [-7.4, 9], [-5.3, -7.6]])
    assert m is not None and abs(m[0] + 7.42) < 1e-9 and abs(m[1] - 8.96) < 1e-9
    assert pv.centre([[-7.4, 9.0]] * 4) is None                       # 4 only
    assert pv.centre([[3.0, 3.0]] * 5) is None                        # 4.2° off: the book's
    w = pv.centre([[0.0, 179.6], [0.0, -179.8], [0.0, 179.9], [0.0, -179.5], [0.0, 179.7]])   # across the wrap
    assert w is not None and abs(w[1] - 179.98) < 1e-9
    assert pv.centre([[6.0, 0.0], [7.5, 0.0], [9.0, 0.0], [10.5, 0.0], [12.0, 0.0]]) is None   # strung out
    assert pv.centre([]) is None


def test_proven_real() -> None:
    assert pv.proven(REAL) == [12]   # the 5th clustered landing, the first blind one; the voided 30.9 u came before


def test_proven_rules() -> None:
    five = [row("landed", "centred", -7.4, 9.0) for _ in range(6)]
    assert pv.proven(five) == [4]
    assert pv.proven([{**r, "session": "x"} if i % 2 else r for i, r in enumerate(five)]) == []   # session only
    assert pv.proven([{**five[0], "own_pic": True}, *five]) == []      # his own picture first
    assert pv.proven([{**r, "rush": True} for r in five]) == []
    assert pv.proven([{**r, "grade": "edge"} for r in five]) == []
    assert pv.proven([{**r, "dpitch": None} for r in five] + [{"note": 1}]) == []


def test_checks() -> None:
    def mark(rows: list[dict], at: int) -> list[dict]:
        return [r | ({"proven": True, "aim_ref": "book"} if i == at else {"proven": False}
                     | ({"aim_ref": "own", "book_ang": [10.0, 20.0]} if i > at else {"aim_ref": "book"}))
                for i, r in enumerate(rows)]
    (name, ok), = pv.checks(mark(REAL, 12))
    assert ok and "5 centred landings" in name and "within 1°" in name and "over 5°" in name
    assert pv.checks([row("landed", "centred", 0.0, 0.0, proven=False)])[0][1]   # the self-test's: none
    assert not pv.checks(mark(REAL, 11))[0][1]                           # moved too early
    bad = mark(REAL, 12)
    bad[13]["book_ang"] = None
    assert not pv.checks(bad)[0][1]                                      # no book angle kept
    bad[13] |= {"book_ang": [1.0, 2.0], "aim_ref": "book"}
    assert not pv.checks(bad)[0][1]                                      # the book's frame after it
