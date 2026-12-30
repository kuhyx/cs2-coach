"""coach.nadeknife: a near-perfect miss holds the ladder (review 1797863474: Under Balcony molotov's
blind misses 0.2 to 0.45° off the book were 214, 329 and 192 u off and each sent him back to the marks)."""
from __future__ import annotations

from coach import nadefragile, nadeplan
from coach import nadeknife as K

UB = "T Under Balcony Molotov From Tetris"


def row(result: str, aim: tuple | None = (0.0, 0.1), feet: float | None = 0.5, **k: object) -> dict:
    return {"session": "s1", "label": UB, "result": result, "landed": result == "landed", "shown": False, "retest": False,
            "first": result == "landed", "level": "test", "why": None if result == "landed" else "", "grade": "centred" if result == "landed" else None,
            "dpitch": round(aim[0], 1) if aim else None, "dyaw": round(aim[1], 1) if aim else None, "aim_01": list(aim) if aim else None,
            "stand_off": [0.0, feet] if feet is not None else None, "aim_in_range": None,
            "knife_edge": False, "knife_rule_ok": True, "knife_before": 0, "knife_back_ok": True, "fragile": False, "fragile_rule_ok": True} | k


def knife(aim: tuple, **k: object) -> dict:
    return row("missed", aim, knife_edge=True, first=False, **k)


def good() -> list[dict]:
    return [row("landed", (0.1, -0.1)), knife((0.42, -0.21)), row("landed", (0.0, 0.1)),
            knife((0.13, -0.33), fragile=True), row("missed", (0.4, -0.2), fragile=True, first=True), row("landed", (-0.2, -0.1), fragile=True)]


def test_aim_takes_the_hundredths_else_the_tenths() -> None:
    assert K.aim({"aim_01": [0.42, -0.21], "dpitch": 0.4, "dyaw": -0.2}) == (0.42, -0.21)
    assert K.aim({"dpitch": 0.4, "dyaw": -0.2}) == (0.4, -0.2)
    assert K.aim({"aim_01": [0.4], "dpitch": None, "dyaw": None}) is None


def test_near_and_feet() -> None:
    assert K.near((0.5, -0.5)) and not K.near((0.51, 0.0)) and not K.near(None)
    assert K.feet(row("missed", feet=2.0)) == 2.0 and K.feet(row("missed", feet=None)) is None


def test_checks_pass_on_a_knife_edge_session() -> None:
    assert all(ok for _, ok in K.checks(good()))
    assert K.count(good()) == 2 and "(2)" in K.checks(good())[2][0]


def test_checks_catch_each_broken_rule() -> None:
    ok = lambda rows: [c[1] for c in K.checks(rows)]
    g = good()
    assert ok([]) == [False, False, True]
    assert ok([{**g[0], "knife_rule_ok": False}, *g[1:]]) == [False, True, True]
    assert ok([{**g[0], "aim_01": None}, *g[1:]]) == [True, False, True]
    assert ok([*g[:5], {**g[5], "aim_01": [-0.3, -0.1]}]) == [True, False, True]   # not the row's tenths
    for bad in ({"aim_01": [0.6, 0.0], "dpitch": 0.6}, {"stand_off": [0.0, 2.5]}, {"stand_off": None}, {"why": "STOOD 9 u LEFT"},
                {"first": True}, {"shown": True}, {"retest": True}, {"result": "wrong_lineup"}):
        assert ok([g[0], {**g[1], **bad}, *g[2:]])[2] is False, bad
    assert ok(g[1:])[2] is False   # no landing at the angle before it
    assert ok([g[0], g[1], {**g[2], "level": "hints"}, *g[3:]])[2] is False   # the rung moved
    assert ok([*g[:4], {**g[3], "fragile": True}])[2] is False   # a third
    assert ok([g[0], g[1]])[2] is True   # the last throw of the session
    assert ok([g[0], {**g[1], "stand_off": [0, 0]}])[2] is True   # right on the spot, as the bot stands


def test_a_bounce_on_a_proven_aim_holds_the_ladder() -> None:
    # Review 1798454969, Mid Doors throw 36: 0.32 / 0.22° off the book, feet on the spot, burst 980 u off.
    rows = [row("landed", (0.36, 0.12)), row("bounced", (0.32, 0.22), 0.0, knife_edge=True, level="fade"),
            row("landed", (0.4, 0.04), level="fade")]
    assert K.checks(rows)[2] == ("every knife-edge miss (1) was one by the rule, held its rung and was no first throw", True)


def test_fragile_from_the_second_knife_edge_miss_and_a_swap() -> None:
    g = good()
    assert all(ok for _, ok in nadefragile.checks(g))
    assert not nadefragile.checks([*g[:3], {**g[3], "fragile": False}, *g[4:]])[2][1]
    v = nadefragile.lineups(g)[UB]
    assert v["verdict"] == "swap" and v["knife_edge"] == 2 and v["stand_tol"] is None
    one = nadefragile.lineups([*g[:2], {**g[2], "fragile": True}])[UB]   # one knife-edge miss: his feet decide as before
    assert one["knife_edge"] == 1 and one["verdict"] == "no_feet"


def test_the_plan_serves_another_way_to_the_landing() -> None:
    other = "T Under Balcony Molotov From Banana"
    book = [{"label": lb, "source": "book", "nade": "molotov", "land": [100.0, 200.0, 10.0], "side": "T", "map": "de_inferno",
             "pos": p, "ang": [0.0, 0.0], "technique": "standing", "radius": 90.0} for lb, p in ((UB, [0.0, 0.0, 0.0]), (other, [900.0, 0.0, 0.0]))]
    assert nadefragile.swaps(good(), book) == {UB}
    assert UB not in {s["label"] for s in nadeplan.plan(book, [{**r, "map": "de_inferno", "t": 1.0, "stage": "aim"} for r in good()])}
