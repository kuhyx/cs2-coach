"""coach.nadeknifeback: near-perfect misses from before the first landing are knife-edge too (review 1798457114),
on the Cart From CT Apts and Banana rows the plugin replays on every throw (KnifeBack.cs)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from unittest import mock

from coach import nadedrill, nadefragile, nadeknife, nadeplan, nadeproven, naderesume, skipped
from coach import nadeknifeback as K

CS = (Path(__file__).parents[1] / "plugins/NadeDrill/KnifeBack.cs").read_text()
CART, BANANA = "T Cart Smoke From CT Apts", "T CT & Boost Smoke From Banana"


def lines(name: str, label: str, **k: object) -> list[dict]:
    raw = re.search(rf'const string {name} = """(.*?)"""', CS, re.S)
    assert raw
    return [{"session": "s1", "label": label, "map": "de_inferno", "t": float(i), "aim_in_range": None, "landed": '"landed"' in ln} | json.loads(ln) | k
            for i, ln in enumerate(raw[1].strip().splitlines())]


def logged(rows: list[dict]) -> list[dict]:
    """The rows as the plugin logs them, its fields filled in by the rule."""
    out, off = [], None
    for r, w in zip(rows, K.replay(rows)):
        off = [round(c, 2) for c in w.move] if w.move else off
        out.append(r | {"knife_before": w.before, "fragile": w.fragile, "knife_back_ok": True, "proven": bool(w.move), "safe_off": off})
    return out


UP = {"placed": {"body": 0.0}}


def test_cart_is_fragile_with_no_safer_aim() -> None:
    w = K.replay(lines("Cart", CART, **UP))
    assert [s.before for s in w] == [0, 0, 0, 0, 0, 0, 3, 0]   # the landing from the exact angles proves nothing
    assert [s.fragile for s in w] == [False] * 6 + [True] * 2 and w[-1].edge == 3 and not any(s.move for s in w)


def test_banana_moves_only_with_an_upright_body() -> None:
    w = K.replay(lines("Banana", BANANA, **UP))
    assert sum(s.before for s in w) == 1 and w[-2].fragile and w[-2].edge == 2
    m = w[-1].move
    assert m and w[-1].safe and abs(m[0] - 0.61) < 1e-9 and abs(m[1] - 0.55) < 1e-9
    assert not w[-1].fragile and w[-1].edge == 0   # a fresh log there
    for k in ({}, {"placed": None}, {"placed": {"at": {}}}, {"placed": {"body": -29.6}}):   # as logged, tilted
        s = K.replay(lines("Banana", BANANA, **k))
        assert s[-1].fragile and not any(x.move for x in s), k


def test_throws_from_the_exact_angles_count_for_nothing() -> None:
    for name in ("Cart", "Banana"):
        w = K.replay(lines(name, "x", drift=[0, 0], **UP))
        assert not any(s.before or s.move for s in w) and not (name == "Cart" and w[-1].fragile)


def test_a_miss_at_the_safer_aim_keeps_the_mark() -> None:
    rows = lines("Banana", BANANA, **UP)
    assert not K.replay([*rows[:-1], {**rows[-2], "result": "bounced", "why": ""}, rows[-1]])[-1].move


def test_no_move_off_his_own_mark_nor_a_second_one() -> None:
    rows = lines("Banana", BANANA, **UP)
    assert not any(s.move for s in K.replay([{**r, "aim_ref": "own"} for r in rows]))
    assert not any(s.move for s in K.replay([{**rows[3], "own_pic": True}, *rows]))
    assert K.replay([{**rows[3], "proven": True}])[0] == K.Step() == K.replay([{"event": "lap"}])[0]


def test_in_range_misses_start_afresh_on_a_moved_mark() -> None:
    log = K.Log()
    for a in ([0, 0], [0, 0], [0, 0]):
        log.add({"result": "landed", "grade": "centred", "aim_01": a})
    for _ in range(nadefragile.N):
        log.add({"result": "missed", "aim_in_range": True, "aim_01": [1.0, 1.0]})
    assert log.fragile and log.edge == 0 and log.safer() is None
    log.moved()
    assert not log.fragile and log.known


def test_checks() -> None:
    good = logged(lines("Banana", BANANA, **UP))
    ok = lambda rows: [c[1] for c in K.checks(rows)]   # noqa: E731
    assert ok(good) == [True, True] and ok([]) == [False, True] and "(knife_before; 1)" in K.checks(good)[1][0]
    assert ok([{**good[0], "knife_back_ok": False}, *good[1:]]) == [False, True]
    assert ok([{**good[0], "knife_before": 1}, *good[1:]]) == [True, False]
    for off in (None, [0.61, 0.5], [0.6]):
        assert ok([*good[:-1], {**good[-1], "safe_off": off}]) == [True, False]
    after = {**good[4], "aim_ref": "own", "knife_edge": True, "fragile": False, "proven": False, "first": False, "knife_rule_ok": True, "dpitch": 0.1, "dyaw": 0.2}
    assert nadeknife.checks([*good[:-1], {**good[-1], "proven": True}, after, after, after])[2][1] is False   # a third there
    assert nadeproven.proven(good) == [9]


def spot(label: str, x: float, land: float = 0.0) -> dict:
    return {"label": label, "source": "book", "nade": "smokegrenade", "side": "T", "map": "de_inferno", "land": [land, 0.0, 0.0],
            "pos": [x, 0.0, 0.0], "ang": [0.0, 0.0], "technique": "standing", "radius": 90.0}


BOOK = [spot(CART, 0.0), spot("Cart other", 900.0), spot(BANANA, 0.0, 5000.0)]


def test_the_next_plan_swaps_cart_at_once_and_keeps_a_safer_mark() -> None:
    old = lines("Cart", CART, stage="aim")   # rows from before the rule: read by it now
    old += [{**r, "stage": "call", "passed": True, "first": True} for r in old[-1:]]   # passed: no blind retest brings it back
    v = nadefragile.lineups(old)[CART]
    assert v["verdict"] == "swap" and v["knife_edge"] == 3 and v["safe_off"] is None
    for recall in (False, True):
        got = [x["label"] for x in nadeplan.plan(BOOK, old, recall=recall)]
        assert CART not in got and "Cart other" in got
    safe = logged(lines("Banana", BANANA, stage="aim", **UP))
    assert nadefragile.lineups(safe)[BANANA]["verdict"] == "safer_aim"
    assert next(x for x in nadeplan.plan(BOOK, safe) if x["label"] == BANANA)["safe_off"] == [0.61, 0.55]
    assert nadefragile.tols([*safe, {**safe[-1], "fragile": True}]) == {}   # fragile there too: the book's again


def test_a_resumed_plan_leaves_the_swapped_one_out(tmp_path: Path) -> None:
    (f := tmp_path / "nades.json").write_text(json.dumps(BOOK))
    body = {"spots": [{**s, "safe_off": [1.0, 1.0]} for s in BOOK], "resume_of": "s1"}
    rows = [*lines("Cart", CART), *logged(lines("Banana", BANANA, **UP))]
    with mock.patch.object(nadeplan, "past_rows", return_value=rows), mock.patch.object(nadedrill, "spot_file", return_value=f):
        got = naderesume.fit(body, "de_inferno")
        assert naderesume.fit({"spots": []}, "de_inferno") == {"spots": []}
    assert got["gone"] == [0] and [s["label"] for s in got["spots"]] == [s["label"] for s in BOOK]
    assert [s.get("safe_off") for s in got["spots"]] == [None, None, [0.61, 0.55]]
    with mock.patch.object(skipped, "gone", return_value={skipped.keys(BOOK)[1]}):
        assert skipped.drop("NadeDrill", "de_inferno", got)["gone"] == [0, 1]
    with mock.patch.object(nadeplan, "past_rows", return_value=[]):
        assert naderesume.fit(body, "de_inferno") is body
