"""coach.matchqueue (review 1797685834, idea 0): a ▶ match session before its map says "Queue now:
PLAY > Premier" at 45 s and 3 min, reads CS2's GO button for its queue state, ends as no_queue at
6 min with no search seen and as long_queue at 15 min still searching."""
from __future__ import annotations

import json
import time
import unittest
from pathlib import Path
from unittest import mock

import pytest
import test_practice  # its fixtures; a module import, so its tests are not collected twice here

from coach import dmblock, dmhint, dmqueue, history, matchqueue, peekserver, practice, review

A = {"drill": "match", "started": 1000.0, "stage": "run", "date": "2026-12-19", "minutes": 20}
MENU = {"seen_map": False, "on_map": False, "cs2": True}
READ = matchqueue.read  # the real one: conftest stubs it for every test


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch) -> dict:
    w: dict = {"go": None, "sent": [], "saved": [], "ended": []}
    monkeypatch.setattr(matchqueue, "read", lambda: w["go"])
    monkeypatch.setattr(dmblock, "_send", lambda head, body: w["sent"].append((head, body)))

    def save(a: dict | None, why: str = "dropped") -> None:
        (w["saved"] if a is not None else w["ended"]).append(dict(a) if a is not None else why)
    monkeypatch.setattr(practice, "_save_active", save)
    return w


def test_only_a_played_match_before_its_map(world: dict) -> None:
    for a, ev in ((A | {"auto": True}, MENU), (A | {"drill": "dm"}, MENU), (A | {"stage": "score"}, MENU),
                  (A, MENU | {"seen_map": True})):
        assert not matchqueue.close(dict(a), ev, 9999.0)
        assert matchqueue.hint(a, ev, 9999.0) is None
    assert world["saved"] == world["ended"] == world["sent"] == []


def test_nudged_at_45_s_and_3_min_then_no_queue_at_6_min(world: dict) -> None:
    a = dict(A)
    assert not matchqueue.close(a, MENU, 1044.0) and world["sent"] == [] and world["saved"] == []
    assert not matchqueue.close(a, MENU, 1045.0)
    assert world["sent"] == [("Queue now: PLAY > Premier", "No search yet: the session ends at 6 min")]
    assert a["queue_told"] == [45] and world["saved"]  # kept: one nudge each, across ticks
    world["go"] = "idle"
    assert not matchqueue.close(a, MENU, 1100.0) and len(world["sent"]) == 1
    assert not matchqueue.close(a, MENU, 1180.0) and len(world["sent"]) == 2 and a["queue_told"] == [45, 180]
    n = len(world["saved"])
    assert not matchqueue.close(a, MENU, 1200.0) and len(world["saved"]) == n  # nothing new: no write
    assert not matchqueue.close(a, MENU, 1000.0 + matchqueue.NO_QUEUE_S - 1)
    assert matchqueue.close(a, MENU, 1000.0 + matchqueue.NO_QUEUE_S)
    assert world["ended"] == ["no_queue"] and world["saved"][-1]["queue_state"] == "idle"


def test_a_search_keeps_it_to_15_min_then_long_queue(world: dict) -> None:
    a = dict(A)
    world["go"] = "searching"
    assert not matchqueue.close(a, MENU, 1030.0)
    assert (a["queue_state"], a["searching_t"]) == ("searching", 1030.0)
    world["go"] = None  # another tab, CS2 not in front: the last state holds
    assert not matchqueue.close(a, MENU, 1000.0 + matchqueue.NO_QUEUE_S)
    assert not matchqueue.close(a, MENU, 1000.0 + matchqueue.LONG_QUEUE_S - 1)
    assert world["sent"] == [] and a["searching_t"] == 1030.0  # searching: no nudge
    assert matchqueue.close(a, MENU, 1000.0 + matchqueue.LONG_QUEUE_S)
    assert world["ended"] == ["long_queue"]


def test_a_search_cancelled_ends_as_no_queue_at_15_min(world: dict) -> None:
    a = dict(A)
    world["go"] = "searching"
    matchqueue.close(a, MENU, 1030.0)
    world["go"] = "idle"
    assert not matchqueue.close(a, MENU, 1100.0)
    assert world["sent"][-1][0] == matchqueue.QUEUE and a["queue_told"] == [45]  # back to GO: told again
    assert not matchqueue.close(a, MENU, 1000.0 + matchqueue.NO_QUEUE_S)  # a search was seen
    assert matchqueue.close(a, MENU, 1000.0 + matchqueue.LONG_QUEUE_S) and world["ended"] == ["no_queue"]


def test_out_of_cs2_is_matchfocus_s_end(world: dict) -> None:
    a = A | {"away_t": 1100.0}  # coach.matchfocus: left_cs2 in its own time
    assert not matchqueue.close(a, MENU, 1000.0 + matchqueue.NO_QUEUE_S) and world["ended"] == []


def test_the_clock_by_default(world: dict) -> None:
    assert matchqueue.close(A | {"started": 0.0}, MENU)  # now: long past 6 min
    assert matchqueue.hint(A | {"started": time.time() + 60}, MENU) is None  # not yet 45 s


def test_the_strip_line_through_dmhint() -> None:
    assert dmhint.hint(A, MENU, 1044.0) is None
    assert dmhint.hint(A, MENU, 1045.0) == "Queue now: PLAY > Premier"
    assert dmhint.hint(A, MENU, 1180.0) == "Queue now: PLAY > Premier · no search: it ends at 6 min"
    assert dmhint.hint(A | {"queue_state": "searching"}, MENU, 1500.0) == matchqueue.SEARCHING
    assert dmhint.hint(A, MENU | {"seen_map": True}, 1500.0) is None


def test_the_go_button(monkeypatch: pytest.MonkeyPatch) -> None:
    colors = {"red": (200, 30, 30), "green": (30, 200, 30), "blue": (30, 30, 220)}
    for c, st in (("red", "searching"), ("green", "idle"), ("blue", None)):
        assert matchqueue._see((0, 0, 1920, 1080), lambda x, y, c=c: colors[c]) == st  # type: ignore[misc]
    assert matchqueue._see((0, 0, 1280, 1024), lambda x, y: colors["red"]) is None  # not 16:9: points off
    looks: list = [lambda see: see((0, 0, 3840, 2160), lambda x, y: colors["green"])]
    monkeypatch.setattr(matchqueue, "_look", lambda see: looks[0](see))
    assert READ() == "idle"

    def broken(see: object) -> str:
        raise OSError("no display")
    looks[0] = broken
    assert READ() is None
    assert dmqueue.color([colors["red"]]) == "red"


def test_history_keeps_the_queue_state_and_review_counts_it(tmp_path: Path) -> None:
    p = tmp_path / "active.json"
    p.write_text(json.dumps(A | {"queue_state": "searching", "searching_t": 1030.0}))
    ev = {"seen_map": False, "on_map_min": 0, "verified": False, "countable": False, "active_min": 0}
    row = history.record(p, "long_queue", lambda a: ev)
    assert row and (row["why"], row["queue_state"]) == ("long_queue", "searching")
    p.write_text(json.dumps(A))
    assert "queue_state" not in (history.record(p, "no_queue", lambda a: ev) or {})  # never read
    bad, _ = review._short(history.load())
    assert [x["why"] for x in bad] == ["long_queue", "no_queue"]
    assert history.played() == {}  # no minutes paid


class TickTest(unittest.TestCase):
    """Through coach.practice._tick: a ▶ match left in CS2's menu ends as no_queue at 6 min."""

    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)
        p = mock.patch.object(peekserver, "stop", lambda force=False: None)
        p.start()
        self.addCleanup(p.stop)

    def test_six_minutes_in_the_menu_end_it_as_no_queue(self) -> None:
        a = practice.start("match")
        a["started"] = time.time() - 60
        practice._save_active(a)
        with mock.patch.object(matchqueue, "read", lambda: "idle"):
            self.assertIsNone(practice._tick())
            self.assertEqual(practice._load_active()["queue_told"], [45])
            self.assertEqual(practice.live()["hint"], matchqueue.QUEUE)
            with mock.patch.object(practice.time, "time", return_value=time.time() + matchqueue.NO_QUEUE_S):
                self.assertIsNone(practice._tick())
        self.assertIsNone(practice._load_active())
        row = history.load()[-1]
        self.assertEqual((row["drill"], row["why"], row["queue_state"]), ("match", "no_queue", "idle"))
        self.assertEqual(self.video, ["stop"])  # its recording stopped too (none started off the map)
