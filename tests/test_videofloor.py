"""A short but complete session keeps its video (review 1797861550: 45 s of video for 54 s on the map)."""
from __future__ import annotations

import unittest

from coach import sessionreview, videofloor

DONE = [{"event": "ready"}, {"stop": 1}, {"event": "complete", "stops": 40}]


def rec(on_map_min: float, rows: list | None = None) -> dict:
    return {"evidence": {"on_map_min": on_map_min}, "rows": rows or []}


class FloorTest(unittest.TestCase):
    def test_complete_warmup_keeps_its_video(self) -> None:
        r = rec(0.9, DONE)  # 54 s on the map: floor 0.75 x 54 = 40.5 s
        self.assertAlmostEqual(videofloor.floor(r), 40.5)
        self.assertIsNone(sessionreview.video_problem(r, 44.866))
        self.assertIn("video rejected: 40 s", sessionreview.video_problem(r, 40.0) or "")

    def test_menu_clip_still_rejected(self) -> None:
        self.assertEqual(videofloor.floor(rec(0.1, DONE)), 20)  # 6 s on the map: floor 20 s
        self.assertIn("rejected", sessionreview.video_problem(rec(0.1, DONE), 4.6) or "")
        self.assertIn("rejected", sessionreview.video_problem(rec(0.9, DONE), 4.6) or "")

    def test_complete_long_session(self) -> None:
        self.assertEqual(videofloor.floor(rec(1.5, DONE)), 60)    # 90 s: min(60, 67.5)
        self.assertEqual(videofloor.floor(rec(14.1, DONE)), 423)  # half of 846 s

    def test_not_complete_keeps_the_60_s_floor(self) -> None:
        self.assertEqual(videofloor.floor(rec(0.9, [{"event": "timeup"}, "x"])), 60)
        self.assertEqual(videofloor.floor({}), 60)
        self.assertIn("rejected", sessionreview.video_problem(rec(0.9), 44.866) or "")
        self.assertFalse(videofloor.complete({"rows": None}))

    def test_cut_session_with_reps_keeps_its_video(self) -> None:
        cut = [{"event": "ready"}, {"result": "afk"}, {"result": "traded"}, {"result": "lost"}, {"result": "traded"}]
        r = rec(1.2, cut)  # review 1798832736: 53.4 s of video for 72 s on the map
        self.assertEqual(videofloor.floor(r), 36)
        self.assertIsNone(sessionreview.video_problem(r, 53.441))
        self.assertIn("rejected", sessionreview.video_problem(r, 4.6) or "")
        self.assertEqual(videofloor.floor(rec(0.3, cut)), 20)
        self.assertEqual(videofloor.floor(rec(0.9, DONE + cut)), 27)  # complete: never stricter than cut

    def test_void_and_afk_reps_do_not_count(self) -> None:
        rows = [{"result": r} for r in ("won", "lost", "void", "afk", "timeout_afk")] + ["x", {"event": "void"}]
        self.assertEqual(videofloor.scored({"rows": rows}), 2)
        self.assertEqual(videofloor.floor(rec(1.2, rows)), 60)


if __name__ == "__main__":
    unittest.main()
