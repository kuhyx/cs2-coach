"""coach.naderecall: lineups passed blind 1, 3, 7 days ago come first, blind (review 1797683317)."""
from __future__ import annotations

from datetime import datetime

from coach import nadedrill, nadeplan, naderecall as R

DAY = 86400.0
NOW = datetime(2026, 12, 19, 12).timestamp()


def row(label, days_ago, landed=True, **kw):
    return {"label": label, "t": NOW - days_ago * DAY, "first": True, "landed": landed, "stage": "aim"} | kw


def test_blind_pass():
    assert R.blind_pass(row("a", 1))
    assert not R.blind_pass(row("a", 1, stage="learn"))
    assert not R.blind_pass(row("a", 1, landed=False))
    assert R.blind_pass(row("a", 1, landed=False, first=False, passed=True, level="test"))
    assert not R.blind_pass(row("a", 1, first=False, passed=True, level="hints"))
    assert not any(R.blind_pass(row("a", 1, **{k: True})) for k in ("suspect", "retest", "shown"))


def test_due_intervals():
    assert R.due([], NOW) is None
    assert R.due([row("a", 0)], NOW) is None           # passed today: tomorrow
    assert R.due([row("a", 1)], NOW) == 0
    assert R.due([row("a", 4)], NOW) == 3
    once = [row("a", 3), row("a", 2, recall=True)]       # a recall land: 3 days on
    assert R.due(once, NOW) is None and R.due(once, NOW + DAY) == 0
    twice = once + [row("a", -1, recall=True)]           # (future rows sort by time) then 7, and 7 stays
    assert R.due(twice, NOW + 7 * DAY) is None and R.due(twice, NOW + 8 * DAY) == 0
    assert R.due(twice + [row("a", -8, recall=True)], NOW + 15 * DAY) == 0
    missed = once + [row("a", 1, landed=False, recall=True)]
    assert R.due(missed, NOW) is None                    # a recall miss: not due until it passes again
    assert R.due(missed + [row("a", 1, landed=False, first=False, passed=True, level="test")], NOW + 2 * DAY) == 2   # passed again: 1 day on
    assert R.due(missed + [row("a", 1, shown=True, recall=True)], NOW) is None   # a shown one is no recall


def test_lap_and_score():
    pick = [{"label": x} for x in ("g1", "g2", "old")]
    each = {"old": {"label": "old"}, "far": {"label": "far"}, "fresh": {"label": "fresh"}}
    rows = [row("old", 1), row("far", 5), row("g1", 0)] + [row(f"x{i}", 2) for i in range(5)]
    got = R.lap(pick, each, rows, NOW)
    assert [x["label"] for x in got] == ["far", "old", "g1", "g2"]
    assert got[0]["recall_n"] == [1, 2] and got[1]["recall"] and "recall" not in got[2]
    many = {f"x{i}": {"label": f"x{i}"} for i in range(5)}
    assert len([x for x in R.lap([], many, rows, NOW) if x.get("recall")]) == R.RECALL
    assert R.lap(pick, {}, [], None) == pick
    first = [row("a", 0, recall=True), row("b", 0, landed=False, recall=True), row("c", 0)]
    assert R.score(first) == {"review_landed": 1, "review_of": 2}
    assert nadedrill.score(first)["review_of"] == 2


def test_plan_serves_the_recall_lap_first():
    def s(label):
        return {"label": label, "source": "book", "difficulty": "medium", "side": "T", "nade": "smokegrenade", "callout": label}
    past = [row("known", 3, stage="learn"), row("known", 3, stage="learn"), row("known", 3), row("going", 0, stage="learn")]
    got = nadeplan.plan([s("going"), s("known"), s("new")], past, recall=True)
    assert [(x["label"], x.get("recall")) for x in got] == [("known", True), ("going", None), ("new", None)]


def test_selftest_stage_and_checks():
    assert R.stage([]) == []
    ss = R.stage([{"label": "a"}, {"label": "b"}])
    assert ss[0]["recall_n"] == [1, 1] and "recall" not in ss[1]
    good = [{"spot": 1, "first": True, "view": "blind", "recall": True, "landed": False}, {"spot": 1, "landed": True}]
    assert R.checks(good) == [(R.checks(good)[0][0], True)]
    assert not R.checks(good[1:])[0][1] and not R.checks(good[::-1])[0][1]
