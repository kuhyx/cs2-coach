"""coach.nadebox: a miss's fix from his own landed aim (review 1797759620: Jungle's height sat inside
his landed range, 2.5 to 7.3° below the book angle, only its side was 0.2° past it)."""
from __future__ import annotations

from coach import nadeaim, nadebox as B

LANDED = [(0.5, 0.3), (1.0, -0.4), (0.2, 0.0), (0.8, 0.1), (0.6, 0.2)]   # pitch 0.2 to 1.0, yaw -0.4 to 0.3


def row(result: str, aim: tuple | None, why: object = None, **k: object) -> dict:
    return {"session": "s1", "label": "Jungle", "result": result, "landed": result == "landed", "why": why,
            "dpitch": aim[0] if aim else None, "dyaw": aim[1] if aim else None} | k


def test_fix_names_each_axis_against_the_box() -> None:
    assert B.fix(LANDED[:4], (0.5, 0.0)) is None                      # four landed: the book angle's line
    assert B.fix(LANDED, (0.5, 0.0)) == "height OK · side OK"
    assert B.fix(LANDED, (0.6, -0.6)) == "height OK · 0.2° more LEFT"   # the review's
    assert B.fix(LANDED, (0.6, 0.9)) == "height OK · 0.6° more RIGHT"
    assert B.fix(LANDED, (1.5, 0.0)) == "0.5° HIGHER · side OK"
    assert B.fix(LANDED, (-0.3, 1.3)) == "0.5° LOWER · 1.0° more RIGHT"
    assert B.fix(LANDED, (1.02, 0.0)) == "height OK · side OK"          # under a hair past the edge: inside


def test_expected_counts_the_landed_throws_before_each_row() -> None:
    rows = [row("landed", a) for a in LANDED[:4]] + [row("missed", (0.5, -0.6)), row("landed", LANDED[4]), row("missed", (0.5, -0.6)),
                                                     row("missed", None), row("missed", (0.5, -0.6), session="s2")]
    assert B.expected(rows) == [None] * 5 + [None, "height OK · 0.2° more LEFT", None, None]


def test_checks() -> None:
    lands = [row("landed", a) for a in LANDED]
    book = row("missed", (0.5, -0.6), "aim 1° more LEFT")
    box = row("missed", (0.5, -0.6), "height OK · 0.2° more LEFT, jump", landed=False)
    ok = lambda rows: B.checks(rows)[0][1]
    assert ok([book, *lands, box])
    assert ok([book, *lands, row("wrong_lineup", (0.5, -0.6), "you threw X, height OK · 0.2° more LEFT"), row("missed", (0.5, 0.0), "no aim", how="stuck")])
    assert not ok([*lands, book])                                       # the book angle's line after five landed
    assert not ok([book, *lands, {**box, "why": "height OK · 0.5° more LEFT"}])
    assert not ok([{**book, "why": "height OK · side OK"}, *lands])   # a box line before five landed
    assert ok([book, *lands, row("missed", None, "")])                  # a row without an aim
    assert any(c[0] == B.checks([])[0][0] for c in nadeaim.checks([]))
