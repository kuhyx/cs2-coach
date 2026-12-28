"""coach.nadestand: the lineups self-test's feet at the release (NadeDrill StandOff.cs)."""
from __future__ import annotations

from coach import nadestand as S
from coach.nadehelp import NEAR
from coach.nadeselfflash import FACE

LABEL = "A" + NEAR
FACE_RT = {"label": "B" + FACE, "landed": True, "land": [1, 2, 3], "retest": True, "grade": "edge", "stand_ring": False,
           "edge": "aim was right, STOOD 40 u LEFT of the spot ring", "stand_off": [0.2, 40.0],
           "aim_in_range": None, "fragile": False, "fragile_rule_ok": True, "knife_rule_ok": True, "knife_before": 0, "knife_back_ok": True}   # coach.nadeedgestood, nadefragile


def row(label: str = "A", **k: object) -> dict:
    return {"label": label, "landed": True, "land": [1, 2, 3], "stand_off": [0.0, 1.0], "stand_ring": False,
            "aim_in_range": None, "fragile": False, "fragile_rule_ok": True, "knife_rule_ok": True, "knife_before": 0, "knife_back_ok": True} | k   # coach.nadefragile


def good() -> list[dict]:
    return [row(), row(LABEL, how="stuck", land=None, stand_off=None),
            row(LABEL, landed=False, why="STOOD 40 u LEFT of the spot ring", stand_off=[-0.3, 40.1]),
            row(), row(LABEL, stand_ring=True), row(LABEL), FACE_RT]


def test_off_and_far() -> None:
    assert S.off(row(stand_off=[3.0, 4.0])) == 5.0
    assert S.off(row(stand_off=None)) is None and S.off(row(stand_off=[1.0])) is None
    assert S.far(row(landed=False, stand_off=[0.0, 17.0]))
    assert not S.far(row(landed=False, stand_off=[0.0, 16.0]))   # not over RING
    assert not S.far(row(stand_off=[0.0, 40.0]))   # landed
    assert not S.far(row(landed=False, stand_off=None))
    assert not S.far(row(landed=False, stand_off=[0.0, 40.0], wrong_lineup="B"))   # another lineup's


def test_checks() -> None:
    assert all(ok for _, ok in S.checks(good()))
    ok = lambda rows, i: S.checks(rows)[i][1]   # noqa: E731
    assert not any(ok([], i) for i in range(3))
    g = good()
    assert not ok([*g[:2], {**g[2], "why": "spot 40 off"}, *g[3:]], 0)
    assert not ok([*g[:2], {**g[2], "why": "STOOD 40 u LEFT / 9 u BACK of the spot ring"}, *g[3:]], 0)
    assert not ok([*g[:2], {**g[2], "why": None}, *g[3:]], 0)
    assert not ok([*g[:2], {**g[2], "stand_off": [0.0, 30.0]}, *g[3:]], 0)
    assert ok([*g[:2], {**g[2], "why": "STOOD 41 u LEFT of the spot ring, aim 20° more LEFT"}, *g[3:]], 0)
    assert not ok([*g[:4], {**g[4], "stand_ring": False}, g[5]], 1)   # the next try without the rings
    assert not ok([*g, row(stand_ring=True)], 1)   # after A's landing
    assert not ok([row("B", stand_ring=True), *g], 1)   # no try before it
    assert ok([*g, row(how="stuck", land=None, stand_off=None)], 2)   # a stuck one logs none
    assert not ok([*g, row(stand_off=None)], 2)
