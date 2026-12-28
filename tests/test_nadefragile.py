"""coach.nadefragile: a lineup whose misses his aim doesn't explain (review 1797862708: B Window HE
missed 262 to 378 u off with 1.2 to 4.2° of aim error while 7.5° of error had landed)."""
from __future__ import annotations

from coach import nadeplan, nadereview
from coach import nadefragile as F

WIN = "CT B Site HE From B Window(Ninja)"
LANDS = [(-7.5, -1.7), (2.0, 4.9), (0.0, 0.0)]   # B Window's landings: pitch -7.5..2.0, yaw -1.7..4.9


def row(result: str, aim: tuple | None = None, label: str = WIN, session: str = "s1", **k: object) -> dict:
    return {"session": session, "label": label, "result": result, "landed": result == "landed", "why": None if result == "landed" else "",
            "grade": "centred" if result == "landed" else None, "dpitch": aim[0] if aim else None, "dyaw": aim[1] if aim else None,
            "aim_in_range": None, "fragile": False, "fragile_rule_ok": True, "stand_off": [0.0, 2.0],
            "aim_01": list(aim) if aim else None, "knife_edge": False, "knife_rule_ok": True, "knife_before": 0, "knife_back_ok": True} | k


def session(miss_off: list[float], land_off: float = 2.0, sid: str = "s1", label: str = WIN) -> list[dict]:
    """Three edge landings, then a miss in range per `miss_off` (his feet's distance)."""
    lands = [row("landed", a, label, sid, grade="edge", stand_off=[0.0, land_off]) for a in LANDS]
    misses = [row("missed", (1.2, 0.7), label, sid, aim_in_range=True, fragile=i >= F.N - 1, stand_off=[0.0, x])
              for i, x in enumerate(miss_off)]
    return lands + misses


def test_inside_widens_each_axis_by_slack() -> None:
    assert F.inside(LANDS, (1.2, 0.7)) and F.inside(LANDS, (-2.1, -0.3)) and F.inside(LANDS, (3.9, 6.8))
    assert not F.inside(LANDS, (4.2, 0.4))   # 2.2° past the top: its fix stays
    assert not F.inside(LANDS, (0.0, -3.8))


def test_expected_takes_the_centred_box_else_every_landing() -> None:
    lands = [row("landed", a, grade="edge") for a in LANDS]
    rows = [row("missed", (1.2, 0.7)), *lands[:2], row("missed", (1.2, 0.7)), lands[2],
            row("missed", (1.2, 0.7)), row("missed", (4.2, 0.4)), row("missed", None), row("bounced", (1.2, 0.7)),
            row("missed", (1.2, 0.7), rush=True), row("missed", (1.2, 0.7), session="s2"), row("landed", (9.0, 9.0), rush=True)]
    assert F.expected(rows) == [None, None, None, None, None, True, False, None, None, None, None, None]
    cent = [row("landed", (0.1 * i, 0.0)) for i in range(3)]
    assert F.expected([*lands, *cent, row("missed", (-2.1, -0.3))])[-1] is False   # the centred box, not every landing


def test_in_range_uses_the_whole_sessions_landings() -> None:
    lands = [row("landed", a, grade="edge") for a in LANDS]
    rows = [row("missed", (1.2, 0.7)), *lands, row("missed", (4.2, 0.4)), row("missed", None), row("missed", (1.2, 0.7), session="s2"),
            row("landed", (1.0, 1.0), label="other")]
    assert F.in_range(rows) == [True, True, True, True, False, False, False, False]
    assert F.in_range(lands[:2]) == [False, False] and F.in_range([]) == []


def test_lineups_tighten_when_the_missed_feet_sat_further_off() -> None:
    v = F.lineups(session([9.0, 10.0, 11.0], land_off=3.0))[WIN]
    assert v == {"session": "s1", "misses_in_range": 3, "landed_feet_u": [3.0, 3.0], "missed_feet_u": [9.0, 11.0],
                 "verdict": "tighten_stand", "knife_edge": 0, "stand_tol": F.TOL_MIN, "safe_off": None}
    assert F.lineups(session([9.0, 10.0, 11.0], land_off=6.5))[WIN]["stand_tol"] == 7.0
    assert F.tols(session([9.0, 10.0, 11.0])) == {WIN: {"stand_tol": F.TOL_MIN}} and F.swaps(session([9.0, 10.0, 11.0]), []) == set()


def test_lineups_swap_when_his_feet_dont_tell_them_apart() -> None:
    assert F.lineups(session([2.0, 1.0, 3.0]))[WIN]["verdict"] == "swap"
    assert F.lineups(session([9.0, 10.0, 11.0], land_off=7.5))[WIN]["verdict"] == "swap"   # no tighter limit than StandOff.Say
    assert F.tols(session([2.0, 1.0, 3.0])) == {}


def test_lineups_no_feet_and_clearing() -> None:
    old = [{**r, "stand_off": None} for r in session([2.0, 2.0, 2.0])]
    v = F.lineups(old)[WIN]
    assert v["verdict"] == "no_feet" and v["landed_feet_u"] is None and v["missed_feet_u"] is None and v["stand_tol"] is None
    assert F.lineups(session([2.0, 2.0])) == {}   # two in range: not fragile
    assert F.lineups([*session([2.0, 2.0, 2.0]), *session([], sid="s2")]) == {}   # a later session not fragile clears it
    assert F.lineups([*session([2.0, 2.0, 2.0]), {"label": WIN, "session": "s3", "event": "lap"}])[WIN]["session"] == "s1"


def test_swaps_and_the_plan_serve_another_way() -> None:
    book = [{"label": k, "nade": "hegrenade", "source": "book", "side": "CT", "land": [0.0, 0.0, 0.0], "radius": 50.0}
            for k in (WIN, "B Window other way")] + [{"label": "Lone", "nade": "hegrenade", "source": "book", "side": "CT",
                                                       "land": [5000.0, 0.0, 0.0], "radius": 50.0}]
    rows = [*session([2.0, 1.0, 3.0]), *session([2.0, 1.0, 3.0], label="Lone")]
    assert F.swaps(rows, book) == {WIN}   # Lone has no other way: it stays
    rows = [{**r, "t": i} for i, r in enumerate(rows)]
    served = {x["label"] for x in nadeplan.plan(book, rows)}
    assert WIN not in served and {"B Window other way", "Lone"} <= served
    tight = [{**r, "t": i} for i, r in enumerate(session([9.0, 10.0, 11.0]))]
    assert next(x for x in nadeplan.plan(book, tight) if x["label"] == WIN)["stand_tol"] == F.TOL_MIN


def test_review_evidence() -> None:
    rows = [{**r, "spot": 1} for r in session([2.0, 1.0, 3.0])]
    assert nadereview.throws(rows)["fragile"][WIN]["verdict"] == "swap"


def test_checks() -> None:
    good = session([2.0, 1.0, 3.0]) + [row("missed", (4.2, 0.4), aim_in_range=False, fragile=True, why="aim 2° HIGHER")]
    ok = lambda rows: [c[1] for c in F.checks(rows)][:3]   # noqa: E731: coach.nadeknife's after them
    assert all(c[1] for c in F.checks(good))
    assert ok([])[:2] == [False, False]
    assert ok([*good[:-1], {**good[-1], "fragile_rule_ok": False}]) == [False, True, True]
    assert ok([*good[:-1], {**good[-1], "aim_in_range": None}]) == [True, False, True]
    assert ok([*good[:3], {**good[3], "why": "aim 1° HIGHER"}, *good[4:]]) == [True, False, True]
    assert ok([*good[:3], {**good[3], "why": "height OK · side OK"}, *good[4:]]) == [True, False, True]
    assert ok([*good[:-1], {**good[-1], "fragile": False}]) == [True, True, False]
    assert ok([*good[:4], {**good[4], "fragile": True}, *good[5:]]) == [True, True, False]
