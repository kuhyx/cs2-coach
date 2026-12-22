"""coach.nadeedgestood: an edge landing with the aim right says where he stood (NadeDrill EdgeStood.cs)."""
from __future__ import annotations

from coach import nadeedge as E
from coach import nadeedgestood as S
from coach.nadeselfflash import FACE

FENCE = "T B Site Close & Fence Molotov"
SAID = "aim was right, STOOD 20 u AHEAD of the spot ring"


def row(dist: float, aim: tuple[float, float], off: list[float] | None = None, **k: object) -> dict:
    return {"session": "s1", "label": FENCE, "nade": "molotov", "result": "landed", "landed": True, "dist": dist,
            "dpitch": aim[0], "dyaw": aim[1], "stand_off": off} | k


def test_aim_right() -> None:
    assert S.aim_right(None, (0.0, 0.2)) and S.aim_right(None, (-0.5, 0.5))   # the book angle's, within Edge.Min
    assert not S.aim_right(None, (0.6, 0.0)) and not S.aim_right(None, (0.0, -0.7))
    assert S.aim_right(S.OK, (3.0, 3.0)) and not S.aim_right("height OK · 0.2° more LEFT", (0.0, 0.0))


def test_line() -> None:
    r = row(94.7, (0.0, 0.2), [-20.0, 1.0], edge=SAID)
    assert S.line(r, None, (0.0, 0.2)) == SAID
    assert S.line(r | {"edge": "STOOD 20 u AHEAD of the spot ring"}, None, (0.0, 0.2)) == S.RIGHT + "STOOD <n> u <way> of the spot ring"
    assert S.line(r | {"edge": "aim was right, STOOD 9 u RIGHT / 30 u BACK of the spot ring"}, None, (0.0, 0.2)).endswith("BACK of the spot ring")
    assert S.line(r | {"stand_off": [6.0, 5.0]}, None, (0.0, 0.2)) is None   # 7.8 u: not over Say
    assert S.line(r | {"stand_off": None}, None, (0.0, 0.2)) is None
    assert S.line(r, None, (2.3, 0.0)) is None   # his aim was off: the fix says so


def test_expected_review_case() -> None:
    """Close & Fence (review 1797771266): 3 centred landings, then the test throw 94.7 u off with his feet off."""
    cent = [row(d, a, [0.0, 0.0], grade="centred") for d, a in ((10.6, (0.0, 0.1)), (2.9, (0.1, 0.0)), (3.7, (-0.1, 0.1)))]
    test = row(94.7, (0.0, 0.1), [-20.0, 0.0], edge=SAID)
    assert E.expected([*cent, test])[-1] == ("edge", SAID)
    assert E.expected([*cent, test | {"edge": None}])[-1] == ("edge", S.RIGHT + "STOOD <n> u <way> of the spot ring")
    assert E.expected([*cent, test | {"dyaw": 0.4}])[-1] == ("edge", None)   # past the box's 0.1° side: no line (Fix: 0.5° or less)
    assert E.expected([*cent, test | {"dist": 30.0}])[-1] == ("centred", None)   # centred: no line
    assert E.expected([*cent, test | {"stand_off": [-2.0, 0.0]}])[-1] == ("edge", None)   # feet on the spot


def test_checks() -> None:
    rt = {"label": "Car" + FACE, "retest": True, "land": [1, 2, 3], "grade": "edge",
          "edge": "aim was right, STOOD 40 u LEFT of the spot ring", "stand_off": [0.3, 40.1]}
    learn = rt | {"retest": False, "edge": None, "stand_off": [0.0, 0.0]}
    ok = lambda rows: S.checks(rows)[0][1]
    assert ok([learn, rt]) and not ok([learn]) and not ok([])
    assert not ok([rt | {"edge": None}]) and not ok([rt | {"stand_off": [0.0, 0.0]}]) and not ok([rt | {"grade": "centred"}])
