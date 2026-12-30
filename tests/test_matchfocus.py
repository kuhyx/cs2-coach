"""coach.matchfocus (review 1797685834, idea 1): a ▶ match session off its map with CS2 not in front
nudges him at 60 s and ends as left_cs2 at 5 min, its off-focus seconds kept in the history."""
from __future__ import annotations

import json
import time
import unittest
from pathlib import Path
from unittest import mock

import pytest
import test_practice  # its fixtures; a module import, so its tests are not collected twice here

from coach import dmaway, dmblock, history, matchfocus, peekserver, practice, review

A = {"drill": "match", "started": 1000.0, "stage": "run", "date": "2026-12-19", "minutes": 20}
MENU = {"seen_map": False, "on_map": False, "cs2": True}
T = 1000.0 + matchfocus.BOOT_S  # past the launch


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch) -> dict:
    w: dict = {"front": False, "sent": [], "saved": [], "ended": []}
    monkeypatch.setattr(dmaway, "front", lambda: w["front"])
    monkeypatch.setattr(dmblock, "_send", lambda head, body: w["sent"].append((head, body)))

    def save(a: dict | None, why: str = "dropped") -> None:
        (w["saved"] if a is not None else w["ended"]).append(dict(a) if a is not None else why)
    monkeypatch.setattr(practice, "_save_active", save)
    return w


def test_only_a_played_match_before_its_map(world: dict) -> None:
    assert matchfocus.applies(A, MENU)
    assert not matchfocus.applies(A | {"auto": True}, MENU)  # his own match: opened on the map
    assert not matchfocus.applies(A | {"drill": "dm"}, MENU)  # DM: coach.dmblock
    assert not matchfocus.applies(A | {"stage": "score"}, MENU)
    assert not matchfocus.applies(A, MENU | {"seen_map": True})  # on its map: the match is on
    assert not matchfocus.close(A | {"drill": "dm"}, MENU, 9999.0)
    assert not matchfocus.close(dict(A), MENU, T - 1)  # CS2 may still be starting
    assert world["saved"] == world["ended"] == world["sent"] == []


def test_away_60_s_nudges_once_then_5_min_ends_it_as_left_cs2(world: dict) -> None:
    a = dict(A)
    assert not matchfocus.close(a, MENU, T)
    assert a["away_t"] == T and world["saved"]
    assert not matchfocus.close(a, MENU, T + matchfocus.AWAY_S - 1) and world["sent"] == []
    assert not matchfocus.close(a, MENU, T + matchfocus.AWAY_S)
    assert world["sent"] == [("Match session: CS2 isn't in front", "Queue or end it")]
    assert not matchfocus.close(a, MENU, T + 200) and len(world["sent"]) == 1  # once a stretch
    assert matchfocus.close(a, MENU, T + matchfocus.END_S)
    assert world["ended"] == ["left_cs2"] and a["off_focus_s"] == matchfocus.END_S


def test_coming_back_starts_over_and_keeps_the_seconds(world: dict) -> None:
    a = dict(A)
    matchfocus.close(a, MENU, T)
    matchfocus.close(a, MENU, T + 70)
    world["front"] = True
    assert not matchfocus.close(a, MENU, T + 100)
    assert (a["away_t"], a["off_focus_s"]) == (None, 100.0)
    n = len(world["saved"])
    assert not matchfocus.close(a, MENU, T + 110) and len(world["saved"]) == n  # in front: nothing to write
    world["front"] = False
    matchfocus.close(a, MENU, T + 120)
    assert not matchfocus.close(a, MENU, T + 120 + matchfocus.END_S - 1)  # a new stretch: 5 min again
    assert len(world["sent"]) == 2  # told again for the new stretch
    assert matchfocus.close(a, MENU, T + 120 + matchfocus.END_S)
    assert a["off_focus_s"] == 100.0 + matchfocus.END_S


def test_the_clock_by_default(world: dict) -> None:
    assert not matchfocus.close(A | {"started": 0.0}, MENU)  # now: far past the launch, just gone


def test_history_keeps_its_seconds_and_review_no_failed_attempt(tmp_path: Path) -> None:
    p = tmp_path / "active.json"
    p.write_text(json.dumps(A | {"off_focus_s": 300.0}))
    row = history.record(p, "left_cs2", lambda a: {"seen_map": False, "on_map_min": 0, "verified": False, "countable": False})
    assert row and (row["why"], row["off_focus_s"]) == ("left_cs2", 300.0)
    assert history.played() == {}  # no minutes paid
    assert review._short(history.load()) == ([], None)  # not a session that fell short


class TickTest(unittest.TestCase):
    """Through coach.practice._tick: a ▶ match he left in the menu ends as left_cs2, not dropped."""

    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)
        for p in (mock.patch.object(peekserver, "stop", lambda force=False: None),
                  mock.patch.object(dmaway, "front", lambda: False)):
            p.start()
            self.addCleanup(p.stop)

    def test_five_minutes_out_of_cs2_before_the_map_end_it(self) -> None:
        a = practice.start("match")
        a["started"] = time.time() - 10 * 60
        practice._save_active(a)
        self.assertIsNone(practice._tick())  # off focus from now on
        self.assertIsNotNone(practice._load_active()["away_t"])
        with mock.patch.object(practice.time, "time", return_value=time.time() + matchfocus.END_S):
            self.assertIsNone(practice._tick())
        self.assertIsNone(practice._load_active())
        row = history.load()[-1]
        self.assertEqual((row["drill"], row["why"]), ("match", "left_cs2"))
        self.assertGreaterEqual(row["off_focus_s"], matchfocus.END_S)
        self.assertEqual(self.video, ["stop"])  # its recording stopped too (none started off the map)
