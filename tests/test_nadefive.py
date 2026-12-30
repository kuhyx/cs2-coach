"""Five smokes a session, the same five until each has landed blind (coach.nadefive, review 1798458821)."""
from __future__ import annotations

import json
import time
from pathlib import Path
from unittest import mock

from coach import nadefive as F
from coach import nadefresh, nadeplan, nadesets

NOW = time.mktime((2026, 12, 28, 13, 0, 0, 0, 0, -1))
AGO = NOW - 10 * 86400   # an earlier day


def lineup(i: int, x: float | None = None, **k: object) -> dict:
    """L<i>, its standing spot `x` (apart from every other's), its landing its own."""
    return {"label": f"L{i}", "nade": "smokegrenade", "source": "book", "side": "T", "land": [i * 1000.0, 0.0, 0.0],
            "radius": 90, "how": "throw", "move": "standing", "pos": [i * 500.0 if x is None else x, 0.0, 0.0], "ang": [0.0, 0.0]} | k


def row(i: int, t: float, landed: bool = True, ses: str = "a", **k: object) -> dict:
    return {"label": f"L{i}", "t": t, "landed": landed, "session": ses, "stage": "aim"} | k


def known(*ids: int) -> list[dict]:
    """Rows of an earlier day that leave each at "aim", never passed blind: under way, not due for recall."""
    return [row(i, AGO + i, stage="learn") for i in ids for _ in range(nadeplan.LEARN_LANDS)]


def five(book: list[dict], rows: list[dict], now: float = NOW) -> list[dict]:
    with mock.patch("time.time", return_value=now):
        return nadeplan.plan(book, rows, recall=True)


def labels(xs: list[dict]) -> set[str]:
    return {x["label"] for x in xs}


def names(*ids: int) -> set[str]:
    return {f"L{i}" for i in ids}


BOOK = [lineup(i) for i in range(20)]


def test_only_the_smokes_drill() -> None:
    flash = lineup(30, nade="flashbang")
    assert F.smokes(BOOK) and F.smokes([*BOOK, flash | {"source": "own"}])
    assert not F.smokes([*BOOK, flash]) and not F.smokes([])
    assert len(five([*BOOK, flash], known(*range(15)))) == nadeplan.SESSION_SPOTS   # the mixed drill keeps its twelve
    assert len(nadeplan.plan(BOOK, known(*range(15)))) == nadeplan.SESSION_SPOTS   # and so does a plan that is no session


def test_five_with_one_new() -> None:
    assert [x["plan"] for x in five(BOOK, [])] == ["new"] * 5   # a map's first session
    assert sorted(x["plan"] for x in five(BOOK, known(0, 1, 2, 3))) == ["going"] * 4 + ["new"]
    assert sorted(x["plan"] for x in five(BOOK, known(0, 1))) == ["going"] * 2 + ["new"] * 3
    assert [x["plan"] for x in five(BOOK, known(*range(8)))] == ["going"] * 5


def test_settled_is_the_last_blind_test_of_the_day() -> None:
    def ok(*rows: dict) -> bool:
        return F.settled(list(rows)) == {"L1"}
    assert ok(row(1, NOW, retest=True)) and ok(row(1, NOW, first=True))
    assert not ok(row(1, NOW))   # practice, no test
    assert not ok(row(1, NOW, first=True, stage="learn")) and not ok(row(1, NOW, first=True, shown=True))
    assert not ok(row(1, NOW, retest=True), row(1, NOW + 1, landed=False, retest=True))
    assert ok(row(1, NOW, landed=False, first=True), row(1, NOW + 1, retest=True))
    assert ok(row(1, NOW, landed=False, suspect=True))   # a bad target or a knife-edge lineup holds nothing
    assert ok(row(1, NOW, landed=False, first=True), row(1, NOW + 1, landed=False, dropped=True))
    assert not ok(row(1, NOW, landed=False, first=True, dropped=False))


def test_today_is_the_days_throws_in_order() -> None:
    a, b = row(1, NOW - 60), row(2, NOW - 30)
    assert F.today([b, row(3, NOW - 86400), {"label": "L1", "t": NOW, "event": "swap"}, {"label": "L4", "landed": True}, a], NOW) == [a, b]


def test_held() -> None:
    each = {f"L{i}": {} for i in range(9)}
    day = [row(i, NOW + i) for i in range(7)]
    assert F.held(day, each, set()) == ["L0", "L1", "L2", "L3", "L4"]
    assert F.held(day[:3], each, {"L0"}) == ["L1", "L2", "L0"]   # the open ones first
    assert F.held(day[:3], {"L1": {}}, set()) == ["L1"]   # plan() cannot serve the others any more
    assert F.held(day[:3], each, names(0, 1, 2)) == [] == F.held([], each, set())
    later = [row(7, NOW + 9, ses="b")]
    assert F.held(day[:2] + later, each, set()) == ["L7"]
    assert F.held(day[:2] + later, each, {"L7"}) == ["L0", "L1"]   # the last session with one open


def test_the_same_five_until_each_landed_its_retest() -> None:
    before = known(*range(8))
    first = labels(five(BOOK, before))
    ids = sorted(int(k[1:]) for k in first)
    day = [row(i, NOW + i, retest=True) for i in ids[:4]] + [row(ids[4], NOW + 99, landed=False, retest=True)]
    again = five(BOOK, before + day, NOW + 900)
    assert labels(again) == first   # one missed: all five come again
    done = day + [row(ids[4], NOW + 1000, ses="b", retest=True)]
    after = labels(five(BOOK, before + done, NOW + 1800))
    assert len(after) == 5 and names(5, 6, 7) <= after   # the three waiting, one new, one of the five for the last place
    assert len(after & first) == 1
    assert names(5, 6, 7) <= labels(five(BOOK, before + day, NOW + 86400))   # held for the day only: the longest unthrown first


def test_sets_come_whole_or_not_at_all() -> None:
    def tagged(xs: list[dict]) -> dict[str, dict]:
        t = nadesets.tags(xs)
        return {x["label"]: x | ({"set": t[x["label"]]} if x["label"] in t else {}) for x in xs}
    each = tagged([lineup(0), lineup(1), lineup(2), lineup(3, 9000.0), lineup(4, 9010.0), lineup(5, 9020.0), lineup(6)])
    got: list[dict] = []
    F._fill(got, [each[k] for k in ("L0", "L1", "L2", "L3", "L0", "L6")], each)
    assert [x["label"] for x in got] == ["L0", "L1", "L2", "L6"]   # the set of three waits for two places
    big = tagged([lineup(i, 9000.0 + i) for i in range(7)])
    got = []
    F._fill(got, [big["L6"]], big)
    assert [x["label"] for x in got] == ["L6", "L0", "L1", "L2", "L3"]   # larger than a session: five of it


def test_a_held_set_keeps_the_lineups_he_did_not_reach() -> None:
    book = [lineup(0, 9000.0), lineup(1, 9010.0), lineup(2, 9020.0), *BOOK[3:]]
    before = known(0, 3, 4, 5, 6, 7)
    first = labels(five(book, before))
    assert names(0, 1, 2) < first   # one under way brought its set
    cut = before + [row(0, NOW), row(3, NOW + 5)]
    assert labels(five(book, cut, NOW + 900)) == first
    new = known(3, 4, 5, 6) + [row(0, NOW, stage="learn"), row(3, NOW + 5)]   # a new one came alone: so again
    assert labels(five(book, new, NOW + 900)) == names(0, 3, 4, 5, 6)


def test_a_settled_lineup_brings_no_new_sibling() -> None:
    book = [lineup(0, 9000.0), lineup(1, 9010.0), lineup(2)]
    rows = known(0) + [row(0, NOW, retest=True)]
    got = F.pick([dict(each, plan="going") for each in book[:1]], [], [], {x["label"]: x for x in book}, rows, NOW + 60)
    assert [x["label"] for x in got] == ["L0"]


def test_order_is_a_walk_after_the_recall_lap() -> None:
    a, b, c, d = lineup(1, 0.0), lineup(2, 5000.0), lineup(3, 100.0), lineup(4, 5100.0)
    assert [x["label"] for x in F.order([a, b, c, d])] == ["L1", "L3", "L2", "L4"]
    got = F.order([a, c, b | {"recall": True, "recall_n": [1, 2]}, d | {"recall": True, "recall_n": [2, 2]}])
    assert [(x["label"], x.get("recall_n")) for x in got] == [("L2", [1, 2]), ("L4", [2, 2]), ("L3", None), ("L1", None)]
    far = a | {"set": {"siblings": [{"label": "L4"}]}}
    assert [x["label"] for x in F.order([far, b, c, d])] == ["L1", "L4", "L2", "L3"]   # its set before a nearer spot
    assert [x["label"] for x in F.order([a, b | {"pos": None}, c])] == ["L1", "L3", "L2"]
    assert F.order([]) == []


def test_recall_lineups_come_first_among_the_five() -> None:
    rows = known(*range(8)) + [row(7, AGO + 50, first=True)]   # passed blind ten days ago: due
    got = five(BOOK, rows)
    assert got[0]["label"] == "L7" and got[0]["recall"] and got[0]["recall_n"] == [1, 1] and len(got) == 5
    assert sum(bool(x.get("recall")) for x in got) == 1


def test_mastered_ones_fill_the_places_left() -> None:
    calls = [row(0, AGO + 60 + n, first=True, stage=st) for n, st in enumerate(["aim", "aim", "call", "call"])]
    got = five(BOOK[:3], known(0, 1) + calls + [row(0, NOW - 86400, first=True, stage="call", recall=True)])
    assert {x["label"]: x["plan"] for x in got} == {"L0": "review", "L1": "going", "L2": "new"}


def test_a_session_has_no_spares_but_one_preview(tmp_path: Path) -> None:
    (tmp_path / "nades_de_dust2.json").write_text(json.dumps(BOOK))
    with mock.patch.object(nadeplan, "past_rows", lambda mp: []), mock.patch.object(nadefresh, "stale", lambda mp, f=None: False):
        body = nadefresh.session("de_dust2", folder=tmp_path, only=("smokegrenade",))
    assert len(body["spots"]) == 5 and body["spares"] == [] and body["fill"]
    assert len(body["previews"]) == 1 and body["previews"][0]["label"] not in labels(body["spots"])
    assert body["spares_why"] == body["plan"]["spares_why"] == "same_five" and body["plan"]["previews"] == 1
    assert F.extra([], [{"label": "p"}, {"label": "q"}])[1] == [{"label": "p"}] and F.extra([], [])[1] == []
