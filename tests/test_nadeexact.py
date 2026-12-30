"""coach.nadeexact: NadeDrill Exact.cs's grade against where the exact angles land, kept between sessions."""
from __future__ import annotations

from coach import nadecentre, nadeedge, nadescore, nadesuspect
from coach import nadeexact as X

SPOT = "T Triple molotov from tetris"
HIT = [-733.2, -2167.3, -180.0]


def row(dist: float | None, aim: tuple[float, float] = (0.0, 0.0), land: list[float] | None = None, **kw) -> dict:
    """A molotov throw of review 1797863474's Triple molotov (ring 120 u, centred under 60 u)."""
    landed = dist is not None and dist <= 120
    return {"session": "s1", "label": SPOT, "nade": "molotov", "landed": landed, "dist": dist,
            "result": "landed" if landed else "missed", "land": land or (HIT if dist else None),
            "dpitch": aim[0], "dyaw": aim[1], **kw}


def test_exact() -> None:
    assert X.exact(row(92.2)) and X.exact(row(92.2, (-0.1, 0.1)))
    assert not X.exact(row(92.2, (0.2, 0.0))) and not X.exact(row(92.2, (0.0, -0.2)))
    assert not X.exact(row(228.8)) and not X.exact(row(92.2, rush=True))
    assert not X.exact({**row(92.2), "dpitch": None}) and not X.exact({**row(92.2), "land": None})


def test_point_and_mark() -> None:
    far = [0.0, 0.0, 0.0]
    rows = [row(92.4, (0.9, 0.1)), row(92.2, (0.0, 0.0), far), row(92.2), {**row(92.2), "label": "other"}]
    assert X.point(SPOT, rows) == far   # the first exact one, the earlier aim-off one out
    assert X.point(SPOT, rows[:1]) is None
    spots = [{"label": SPOT, "source": "book"}, {"label": "none"}]
    assert X.mark(spots, rows) == [{"label": SPOT, "source": "book", "exact_land": far}, {"label": "none"}]
    assert "exact_land" not in spots[0]   # copies


def doors(dist: float, aim: tuple[float, float], land: list[float], **kw) -> dict:
    """A throw of review 1798458821's B Doors From Upper Tunnels (a smoke: ring 90 u, centred under 45 u)."""
    return {**row(dist, aim, land), "label": "T B Doors Smoke From Upper Tunnels", "nade": "smokegrenade", "stand_off": [0.0, 0.0], **kw}


THREE = [doors(74.0, (0.5, 0.3), [-1291.9, 2254.3, 3.3]), doors(56.3, (-0.5, 0.4), [-1311.5, 2281.9, 4.9]),
         doors(49.3, (0.0, 0.2), [-1300.3, 2283.0, 5.3])]


def test_on_mark() -> None:
    assert [X.on_mark(r) for r in THREE] == [False, False, True]
    assert X.on_mark(row(92.2, (-0.3, 0.3))) and not X.on_mark(row(92.2, (0.4, 0.0)))   # no feet logged
    assert not X.on_mark({**THREE[2], "stand_off": [6.0, 6.0]})   # 8.5 u off the spot: EDGE, he stood off it
    assert not X.on_mark({**THREE[2], "own_pic": True}) and not X.on_mark({**THREE[2], "rush": True})
    assert X.on_mark({**THREE[0], "exact_near": True}) and not X.on_mark({**THREE[2], "exact_near": False})   # the plugin's word
    assert not X.on_mark({**THREE[2], "exact_near": True, "land": None})


def test_b_doors_third_throw_is_centred() -> None:
    assert X.expected(THREE, test=False) == [(None, None), (None, None), (THREE[2]["land"], 0.0)]
    assert [g for g, _ in nadeedge.expected(THREE, test=False)] == ["edge", "edge", "centred"]   # was edge, and left the session
    feet_off = [*THREE[:2], {**THREE[2], "stand_off": [20.0, 0.0]}]
    assert nadeedge.expected(feet_off, test=False)[2][0] == "edge"


def test_lent_until_an_exact_one() -> None:
    lent, exact = THREE[2]["land"], [-1330.0, 2290.0, 5.0]
    label = THREE[0]["label"]
    later = doors(56.3, (-0.5, 0.4), [-1311.5, 2281.9, 4.9])   # by the lent land: 11.3 u
    hit = doors(70.0, (0.1, 0.0), exact)
    rows = [THREE[2], later, hit, later]
    assert X.expected(rows, test=False) == [(lent, 0.0), (lent, 11.3), (exact, 0.0), (exact, 20.2)]
    assert X.mark([{"label": label}], rows[:2]) == [{"label": label, "exact_land": lent, "exact_near": True}]
    assert X.mark([{"label": label}], rows) == [{"label": label, "exact_land": exact}]   # replaced
    off = {**hit, "stand_off": [20.0, 0.0]}   # exact, his feet off: not graded by itself
    assert X.expected([THREE[2], off], test=False)[1][0] == lent


def test_suspect_mark_adds_it() -> None:
    s = {"label": SPOT, "source": "book", "land": [-700.0, -2100.0, -180.0], "radius": 120.0}
    assert nadesuspect.mark([s], [row(92.2)])[0]["exact_land"] == HIT


def test_expected_his_rows() -> None:
    """His 9 landings at 92.2 u, 0.0° off: centred from the first one with the aim on the mark on."""
    first = [row(92.4, (0.9, 0.1)), row(228.8, (1.3, 4.2)), row(92.2, (-0.3, 0.1)), row(92.2, (0.0, 0.0)),
             row(92.2, (0.0, -0.1), [-733.2, -2168.9, -180.0]), row(None, how="stuck")]
    got = X.expected(first, test=False)
    assert got[:4] == [(None, None), (None, None), (HIT, 0.0), (HIT, 0.0)]
    assert got[4] == (HIT, 1.6)
    assert got[5] == (HIT, None)   # a point, no burst
    assert [g for g, _ in nadeedge.expected(first, test=False)] == ["edge", None, "centred", "centred", "centred", None]
    nxt = [row(92.2, session="s2", retest=True)]
    assert X.expected(first + nxt, test=False)[-1] == (HIT, 0.0)   # kept between sessions
    grade = nadeedge.expected(first + nxt, test=False)[-1][0]
    assert grade == "centred" and nadescore.clean({**nxt[0], "grade": grade})   # the retest counts
    assert X.expected(first) == [(None, None)] * 6   # a self-test's: only the TEST copy


def test_expected_far_not_centred() -> None:
    rows = [row(92.2), row(92.2, land=[-733.2, -2067.3, -180.0])]   # 100 u from the first: still edge
    assert X.expected(rows, test=False)[1] == (HIT, 100.0)
    assert nadeedge.expected(rows, test=False)[1][0] == "edge"


def test_stage() -> None:
    c = {"label": "CT A Car Bottom Flash" + nadecentre.TEST, "land": [1.0, 2.0, 3.0], "stage": "aim", "centre_test": True}
    assert X.stage([c]) == [{**c, "exact_land": [1.0, 2.0, 3.0 + X.UP]},
                            {**c, "label": "CT A Car Bottom Flash" + X.TEST, "centre_test": False, "exact_test": True}]
    assert X.stage([]) == []


def staged() -> list[dict]:
    base = {"session": "t", "nade": "flashbang", "landed": True, "result": "landed", "dist": 178.0,
            "land": [1778.1, 1813.1, 26.8], "dpitch": 0.0, "dyaw": 0.0, "exact_near": False, "exact_rule_ok": True}
    on = {**base, "label": "CT A Car Bottom Flash" + X.TEST, "grade": "centred", "exact_land": base["land"], "exact_dist": 0.0, "exact_near": True}
    mine = [{**on, "dyaw": 0.2}, on, on]
    far = [{**base, "label": "CT A Car Bottom Flash" + nadecentre.TEST, "grade": "edge", "exact_land": [1.0, 2.0, 5000.0], "exact_dist": 5300.0}] * 2
    other = [{**base, "label": "CT A Car Bottom Flash (edge aim)", "grade": "edge", "exact_land": None, "exact_dist": None}]
    return other + far + mine


def test_checks() -> None:
    rows = staged()
    assert [ok for _, ok in X.checks(rows)] == [True, True]
    assert [ok for _, ok in X.checks(rows[:-2])] == [False, True]   # no later one
    assert [ok for _, ok in X.checks(rows[:-3])] == [False, True]   # never graded so
    assert X.checks([*rows[:-3], *rows[-2:]])[0][1] is False   # no 0.2° one
    assert X.checks([*rows[:-1], {**rows[-1], "exact_rule_ok": False}])[0][1] is False
    assert X.checks([{**rows[0], "exact_near": True}, *rows[1:]])[0][1] is False   # another copy's
    assert X.checks([*rows[:-1], {**rows[-1], "exact_dist": 9.0}])[0][1] is False   # off the mirror
    assert X.checks([{**rows[0], "exact_land": [1.0, 2.0, 3.0]}, *rows[1:]])[1][1] is False   # leaked
    assert X.checks([rows[0], {**rows[1], "exact_dist": 3.0}, *rows[2:]])[1][1] is False   # not the staged far one
    assert X.checks([r for r in rows if nadecentre.TEST not in r["label"]])[1][1] is False   # none staged
    assert [g for g, _ in nadeedge.expected(rows)][-3:] == ["centred"] * 3
