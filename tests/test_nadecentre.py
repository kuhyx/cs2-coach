"""coach.nadecentre: NadeDrill Centre.cs's grade against where the lineup really lands, and its checks."""
from __future__ import annotations

from coach import nadecentre as C, nadeedge, nadescore, nadeselfflash

SPOT = "T Default Molotov From Long (jumpthrow)"


def row(dist: float | None, land: list[float] | None = None, aim: tuple[float, float] = (0.0, 0.0), **kw) -> dict:
    """A molotov throw of review 1797862708's T Default (ring 120 u, centred under 60 u)."""
    landed = dist is not None and dist <= 120
    return {"session": "s1", "label": SPOT, "nade": "molotov", "landed": landed, "dist": dist,
            "result": "landed" if landed else "missed", "land": land if land else [1030.0, 2385.0, 126.0] if dist else None,
            "dpitch": aim[0], "dyaw": aim[1], **kw}


def test_centre() -> None:
    a, b, c, far = [0.0, 0.0, 0.0], [3.0, 0.0, 0.0], [0.0, 3.0, 0.0], [200.0, 0.0, 0.0]
    assert C.centre([a, b], 60.0) is None   # two: not enough
    assert C.centre([far, a, b, c], 60.0) == [1.0, 1.0, 0.0]   # the biggest group, the far one out
    assert C.centre([a, [70.0, 0, 0], [140.0, 0, 0]], 60.0) is None   # chained, no 3 under 60 u of one
    assert C.centre([], 60.0) is None


def test_expected_his_rows() -> None:
    rows = [row(100.7, aim=(0.1, 0.1), shown=True), row(1108.2, aim=(-3.1, -0.3)), row(100.1), row(100.7, [1031.0, 2385.0, 126.0], aim=(0.4, 0.3)),
            row(100.0, [1030.0, 2386.0, 126.0]), row(99.0, [1031.0, 2386.0, 126.0], retest=True), row(None, aim=(0.0, 0.0), how="stuck")]
    got = C.expected(rows, test=False)
    assert got[:4] == [(None, None)] * 4   # 3 near-book edge landings before it: from the 5th
    assert got[4] == ([1030.3, 2385.0, 126.0], 1.1)
    assert got[5] == ([1030.2, 2385.2, 126.0], 1.1)
    assert got[6] == ([1030.4, 2385.4, 126.0], None)   # a centre, no burst
    grades = [g for g, _ in nadeedge.expected(rows, test=False)]
    assert grades == ["centred", None, "centred", "centred", "centred", "centred", None]   # the first four: by the 1st's exact land (coach.nadeexact)
    assert [g for g, _ in nadeedge.expected([{**r, "dpitch": 0.4} for r in rows], test=False)] == ["edge", None, "edge", "edge", "centred", "centred", None]
    assert nadescore.clean({**rows[5], "grade": grades[5]})   # the retest counts as landed
    assert C.expected(rows) == [(None, None)] * 7   # a self-test's: only the staged copy


def test_expected_leaves_out() -> None:
    near = [row(100.0)] * 3
    off = [row(100.0, aim=(0.5, 0.2))] * 3   # 0.54° from the angles
    centred = [row(30.0)] * 3                # centred on the book: no other centre needed
    rushed = [row(100.0, rush=True)] * 3
    other = [row(100.0, session="s2")] * 3
    for before in (off, centred, rushed, other):
        assert C.expected([*before, row(100.0)], test=False)[-1] == (None, None)
    assert C.expected([*near, row(100.0)], test=False)[-1] == ([1030.0, 2385.0, 126.0], 0.0)


def staged(n: int = 5) -> list[dict]:
    label = "CT A Car Bottom Flash" + C.TEST
    out, seen = [], []
    for i in range(n):
        r = {"session": "t", "label": label, "nade": "flashbang", "landed": True, "result": "landed", "dist": 178.0,
             "land": [1778.1, 1813.1, 26.8], "dpitch": 0.0, "dyaw": 0.0}
        c = C.centre(seen, 60.0)
        r |= {"centre": c, "centre_dist": 0.0 if c else None, "grade": "centred" if c else "edge"}
        seen.append(r["land"])
        out.append(r)
    face = {"session": "t", "label": "CT A Car Bottom Flash (edge aim)", "nade": "flashbang", "landed": True, "result": "landed",
            "dist": 178.0, "land": [1778.1, 1813.1, 26.8], "dpitch": 0.0, "dyaw": 0.0, "centre": None, "centre_dist": None, "grade": "edge"}
    return [face] * 4 + out


def test_checks() -> None:
    rows = staged()
    assert [ok for _, ok in C.checks(rows)] == [True, True]
    assert [ok for _, ok in C.checks(staged(3))] == [False, True]   # never graded by a centre
    bad = [*rows[:-1], {**rows[-1], "centre_dist": 9.0}]
    assert [ok for _, ok in C.checks(bad)] == [True, False]
    leak = [{**rows[0], "centre": [1.0, 2.0, 3.0]}, *rows[1:]]
    assert C.checks(leak)[1][1] is False
    assert C.checks([{k: v for k, v in r.items() if k != "centre"} for r in rows])[1][1] is False   # none logged
    assert C.checks([{**r, "dist": None} if r["grade"] == "centred" else r for r in rows])[0][1] is False


def test_near() -> None:
    assert C._near(None, None) and not C._near(None, 1.0) and not C._near([1.0], None)
    assert C._near(1.0, 1.15) and not C._near(1.0, 1.3)
    assert C._near([1.0, 2.0, 3.0], [1.1, 2.0, 3.0])


def test_stage() -> None:
    car = {"label": "CT A " + nadeselfflash.CAR, "nade": "flashbang", "ang": [-10.0, 90.0], "stage": "learn"}
    smoke = {"label": nadeselfflash.CAR + " smoke", "nade": "smokegrenade", "ang": [0.0, 0.0]}
    assert C.stage([smoke, car]) == [{**car, "label": car["label"] + C.TEST, "stage": "aim",
                                      "ang": [nadeselfflash.PITCH, 90.0], "centre_test": True}]
    assert C.stage([smoke]) == []
