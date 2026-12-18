"""Crosshair picks 1797509004-0/2, 1797509079-6 (2026-12-17): a crashed session resumes, shots
count only inside reps, the video starts with the first rep and a short one is not reviewed."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import history, recording, serverdrills, sessionreview


class CrashTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.h = self.tmp / "history.jsonl"
        self.active = self.tmp / "active.json"
        self.active.write_text(json.dumps({"drill": "xhair", "date": "2026-12-17", "started": 1.0,
                                           "server": "1-de_mirage", "map": "de_mirage", "minutes": 15}))
        p = mock.patch.object(history, "HISTORY", self.h)
        p.start()
        self.addCleanup(p.stop)

    def record(self, **ev: object) -> dict:
        base = {"seen_map": True, "verified": False, "gsi": False, "on_map": True, "active_min": 4,
                "countable": True}
        with mock.patch.object(serverdrills, "rows", return_value=[{"spot": 3, "result": "won"}, {"spot": 7}]):
            return history.record(self.active, "dropped", lambda a: base | ev)  # type: ignore[return-value]

    def test_gone_from_the_server_is_a_crash_and_resumes(self) -> None:
        self.assertEqual(self.record()["why"], "crashed")
        # its minutes: the day's left, from played() like any session's (the crashed one's 4 active are in it)
        self.assertEqual(history.resume("xhair", "de_mirage", "2026-12-17", self.h), {"start_spot": 7})
        self.assertEqual(history.resume("xhair", "de_dust2", "2026-12-17", self.h), {})
        self.assertEqual(history.resumable("2026-12-17", self.h), ["xhair"])
        self.assertEqual(history.resume("xhair", "de_mirage", "2026-12-18", self.h), {})
        self.assertEqual(history.played(self.h), {"2026-12-17": {"xhair": 4}})

    def test_still_on_the_map_is_a_drop(self) -> None:
        self.assertEqual(self.record(gsi=True)["why"], "dropped")
        self.assertEqual(history.resumable("2026-12-17", self.h), [])


class LiveShotsTest(unittest.TestCase):
    def test_only_shots_inside_reps(self) -> None:
        rows = [{"t": 110.0, "secs": 5.0, "result": "won"}, {"t": 130.0, "secs": 4.0, "result": "lost"}]
        self.assertEqual(serverdrills.rep_windows("xhair", rows), [(104.8, 110.2), (125.8, 130.2)])
        self.assertEqual(serverdrills.rep_windows("strafe", rows), [])
        clicks = [(100.0, "b+", "1"), (106.0, "b+", "1"), (106.1, "b-", "1"), (128.0, "b+", "1"), (128.5, "b+", "2")]
        ev = {"shots": 3, "need_shots": 2, "seen_map": True, "ok_time": True}
        with mock.patch.object(serverdrills, "rows", return_value=rows):
            serverdrills.evidence("xhair", ev, "s", [(0.0, 200.0)], "gate_runs", clicks)
        self.assertEqual((ev["shots"], ev["idle_shots"], ev["ok_shots"], ev["verified"]), (2, 1, True, True))

    def test_started_reads_the_plugins_clock(self) -> None:
        d = Path(tempfile.mkdtemp())
        self.assertFalse(serverdrills.started("xhair", "s1", d))
        (d / "clock.json").write_text(json.dumps({"session": "s1", "started": 5.0}))
        self.assertTrue(serverdrills.started("xhair", "s1", d))
        self.assertFalse(serverdrills.started("xhair", "s2", d))


class VideoTest(unittest.TestCase):
    def test_follow_starts_once_with_the_first_rep(self) -> None:
        started: list[str] = []
        a = {"drill": "xhair", "server": "s1"}
        with mock.patch.object(recording.video, "start", lambda: started.append("x")), \
                mock.patch.object(serverdrills, "started", side_effect=[False, True]):
            self.assertFalse(recording.follow(a))
            self.assertTrue(recording.follow(a))
            self.assertFalse(recording.follow(a))  # already on
        self.assertEqual(started, ["x"])
        self.assertIn("video", a)
        self.assertFalse(recording.follow({"drill": "dm"}))

    def test_short_video_rejected(self) -> None:
        rec = {"evidence": {"on_map_min": 14.1}}
        self.assertIn("video rejected: 5 s", sessionreview.video_problem(rec, 4.6) or "")
        self.assertIn("rejected", sessionreview.video_problem(rec, 300.0) or "")
        self.assertIsNone(sessionreview.video_problem(rec, 800.0))
        self.assertIsNone(sessionreview.video_problem({}, 61.0))


if __name__ == "__main__":
    unittest.main()
