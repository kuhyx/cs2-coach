"""coach.nadebox: a miss's fix from his own centred landed aim (review 1797759620: Jungle's height sat
inside his landed range, 2.5 to 7.3° below the book angle, only its side was 0.2° past it; review
1797769308: Cart's box held an edge landing at -8.5° yaw, so a -7.9° bounce said "side OK")."""
from __future__ import annotations

from coach import nadeaim, nadebox as B

LANDED = [(0.5, 0.3), (1.0, -0.4), (0.2, 0.0), (0.8, 0.1), (0.6, 0.2)]   # pitch 0.2 to 1.0, yaw -0.4 to 0.3


def row(result: str, aim: tuple | None, why: object = None, grade: str | None = None, **k: object) -> dict:
    return {"session": "s1", "label": "Jungle", "result": result, "landed": result == "landed", "why": why,
            "grade": grade or ("centred" if result == "landed" else None),
            "dpitch": aim[0] if aim else None, "dyaw": aim[1] if aim else None} | k


def test_fix_names_each_axis_against_the_box() -> None:
    assert B.fix(LANDED[:4], (0.5, 0.0)) is None                      # four landed: the book angle's line (MIN)
    assert B.fix(LANDED[:3], (0.5, 0.0), B.CENTRED_MIN) == "height OK · side OK"
    assert B.fix(LANDED[:2], (0.5, 0.0), B.CENTRED_MIN) is None
    assert B.fix(LANDED, (0.5, 0.0)) == "height OK · side OK"
    assert B.fix(LANDED, (0.6, -0.6)) == "height OK · 0.2° more LEFT"   # the review's
    assert B.fix(LANDED, (0.6, 0.9)) == "height OK · 0.6° more RIGHT"
    assert B.fix(LANDED, (1.5, 0.0)) == "0.5° HIGHER · side OK"
    assert B.fix(LANDED, (-0.3, 1.3)) == "0.5° LOWER · 1.0° more RIGHT"
    assert B.fix(LANDED, (1.02, 0.0)) == "height OK · side OK"          # under a hair past the edge: inside


def test_expected_counts_the_centred_landings_before_each_row() -> None:
    rows = [row("landed", a) for a in LANDED[:2]] + [row("missed", (0.5, -0.6)), row("landed", LANDED[2]), row("missed", (0.5, -0.6)),
                                                     row("missed", None), row("missed", (0.5, -0.6), session="s2")]
    assert B.expected(rows) == [None] * 4 + ["height OK · 0.2° more LEFT", None, None]
    assert B.box_from(rows) == ["book"] * 4 + ["centred", None, "book"]


def test_an_edge_landing_is_no_part_of_the_box() -> None:
    """Review 1797769308: Cart's centred yaws -0.6 to +0.1, an edge one at -8.5 (161 u off): a bounce at
    -7.9 said "side OK"; built from the centred ones it is 7.3° past the box's -0.6 edge, "more LEFT"
    (a dyaw under the box: as LandBox.Book's "more LEFT" for a negative dyaw)."""
    cent = [row("landed", a, label="Cart") for a in [(0.0, -0.6), (0.3, 0.1), (0.1, -0.2)]]
    edge = row("landed", (-0.4, -8.5), grade="edge", label="Cart")
    bounce = row("bounced", (0.3, -7.9), label="Cart")
    assert B.expected([*cent[:2], edge, bounce]) == [None] * 4          # two centred, one edge: the book angle's
    assert B.box_from([*cent[:2], edge, bounce])[-1] == "book"
    assert B.expected([edge, *cent, bounce])[-1] == "height OK · 7.3° more LEFT"
    assert B.fix([(0.0, -0.6), (0.3, 0.1), (0.1, -0.2), (-0.4, -8.5)], (0.3, -7.9), B.CENTRED_MIN) == "height OK · side OK"   # with the edge one


def test_checks() -> None:
    lands = [row("landed", a, box_from="book") for a in LANDED[:3]]
    book = row("missed", (0.5, -0.6), "aim 1° more LEFT", box_from="book")
    box = row("missed", (0.5, -0.6), "height OK · 0.2° more LEFT, jump", landed=False, box_from="centred")
    ok = lambda rows: all(c[1] for c in B.checks(rows))
    assert ok([book, *lands, box])
    assert ok([book, *lands, row("wrong_lineup", (0.5, -0.6), "you threw X, height OK · 0.2° more LEFT", box_from="centred"),
               row("missed", None, "no aim", how="stuck")])
    assert not ok([*lands, {**book, "box_from": "centred"}])           # the book angle's line after three centred
    assert not ok([book, *lands, {**box, "why": "height OK · 0.5° more LEFT"}])
    assert not ok([{**book, "why": "height OK · side OK"}, *lands])   # a box line before three centred
    assert not ok([book, *lands, {**box, "box_from": "book"}])          # the line was the box's, the row says book
    assert not ok([{**book, "box_from": None}, *lands])
    edged = [{**r, "grade": "edge"} for r in lands]
    assert ok([book, *edged, {**book}]) and not ok([book, *edged, box])   # edge landings: still the book angle's
    assert ok([book, *lands, row("missed", None, "", box_from=None)])   # a row without an aim
    inside = {**box, "why": "", "aim_in_range": True}   # coach.nadefragile: in his landed range, no aim fix
    assert ok([book, *lands, inside]) and not ok([book, *lands, {**inside, "why": "height OK · 0.2° more LEFT"}])
    assert {c[0] for c in B.checks([])} <= {c[0] for c in nadeaim.checks([])}
