"""No shooting between reps (idea 1797519772-8): coach.safety and the xhair self-test's checks."""
from __future__ import annotations

import unittest
from unittest import mock

from coach import peektest, safety, serverdrills
from coach import xhairreplay as xr
from coach.paths import ROOT


def rep(idle: int = 0, fired: int = 0, armed: bool = False) -> dict:
    return {"result": "lost", "idle": idle, "idle_fired": fired, "idle_armed": armed}


class SafetyTest(unittest.TestCase):
    def test_safe(self) -> None:
        # the first rep may start armed (before his first held tick); every later pause may not
        self.assertTrue(safety.safe_ok([rep(armed=True), rep(), rep(idle=2)]))
        self.assertFalse(safety.safe_ok([rep(), rep(armed=True)]))
        self.assertFalse(safety.safe_ok([rep(), rep(fired=1)]))
        self.assertFalse(safety.safe_ok([rep()]))                          # one rep: no pause seen
        self.assertFalse(safety.safe_ok([rep(), {"result": "won"}]))       # an older plugin: no rows
        self.assertFalse(safety.safe_ok([rep(), {"event": "complete", "idle": 0}]))  # the end row is no rep

    def test_pressed(self) -> None:
        self.assertTrue(safety.pressed_ok([rep(), rep(idle=1)]))
        self.assertFalse(safety.pressed_ok([rep(), rep()]))
        self.assertFalse(safety.pressed_ok([{"event": "complete", "idle": 3}]))

    def test_in_xhair_checks(self) -> None:
        names = dict(xr.test_checks([rep(), rep(idle=1)]))
        ours = [n for n in names if "between reps" in n]
        self.assertEqual(len(ours), 2)
        self.assertTrue(all(names[n] for n in ours))

    def test_held_from_the_reps_end(self) -> None:
        # as in the peek drill (6b293d8): a rep's end in OnTick (a timeout, height, slow) holds his weapons at once
        d = ROOT / "plugins" / "XhairReplay"
        main, judge = (d / "XhairReplay.cs").read_text(), (d / "XhairReplay.Judge.cs").read_text()
        self.assertIn('Server.ExecuteCommand("bot_stop 1");\n        Unarmed();', (d / "XhairReplay.Safety.cs").read_text())
        self.assertEqual((main.count("RepOver();"), judge.count("RepOver();")), (1, 2))  # Restart; EndRep, he left
        self.assertEqual(main.count('ExecuteCommand("bot_stop 1");'), 1)  # StartRep's, before a rep
        self.assertNotIn('"bot_stop 1"', judge)

    def test_a_skipped_reps_clicks_go_to_the_next_row(self) -> None:
        # a skipped rep writes no row: the click of the pause before it was in none (2026-12-23, an xhair e2e)
        self.assertIn("Since += _took.Since;", (ROOT / "plugins/DrillCore/Safety.cs").read_text())
        users = {f.parent.name for f in (ROOT / "plugins").glob("*/*.cs") if "_safety.Take(" in f.read_text()}
        self.assertEqual(users, {"XhairReplay", "PeekReplay"})
        for p in users:
            self.assertIn("if (RepOn) _safety.GiveBack();", (ROOT / "plugins" / p / f"{p}.Skip.cs").read_text())


class PeeksTest(unittest.TestCase):
    """The peek drill (idea 1797596495-4): its self-test checks the held pauses; its shots are its
    reps' bullets, its first shots windowed to its reps (coach.sessionreview reads rep_windows)."""

    def test_in_peek_checks(self) -> None:
        names = [n for n, ok in peektest.checks([rep(), rep(idle=1), rep(armed=True)]) if "between reps" in n and not ok]
        self.assertEqual(names, [safety.checks([])[0][0]])  # a later rep began armed

    def test_shots_are_the_rows_bullets(self) -> None:
        rows = [{"t": 110.0, "secs": 5.0, "result": "won", "shots": 6}, {"t": 130.0, "secs": 4.0, "result": "lost", "shots": 25},
                {"t": 131.0, "event": "timeup", "idle": 3}]
        self.assertEqual(serverdrills.rep_windows("peeks", rows), [(104.8, 110.2), (125.8, 130.2)])
        clicks = [(100.0, "b+", "1"), (106.0, "b+", "1"), (120.0, "b+", "1"), (128.0, "b+", "1"), (128.5, "b+", "2")]
        ev = {"shots": 4, "need_shots": 30, "seen_map": True, "ok_time": True}
        with mock.patch.object(serverdrills, "rows", return_value=rows):
            serverdrills.evidence("peeks", ev, "s", [(0.0, 200.0)], "head_first_pct", clicks)
        self.assertEqual((ev["shots"], ev["idle_shots"], ev["ok_shots"]), (31, 2, True))
        ev = {"shots": 4, "need_shots": 32, "seen_map": True, "ok_time": True}
        with mock.patch.object(serverdrills, "rows", return_value=rows):
            serverdrills.evidence("peeks", ev, "s", [(0.0, 200.0)], "head_first_pct", clicks)
        self.assertEqual((ev["shots"], ev["ok_shots"], ev["verified"]), (31, False, False))

    def test_held_from_the_reps_end(self) -> None:
        # a rep's end holds his weapons at once: a shot in the tick after a timeout went off between reps (26d500c's ship)
        d = ROOT / "plugins" / "PeekReplay"
        main, end = (d / "PeekReplay.cs").read_text(), (d / "PeekReplay.End.cs").read_text()
        self.assertIn('Server.ExecuteCommand("bot_stop 1");\n        Unarmed();', (d / "PeekReplay.Safety.cs").read_text())
        self.assertEqual((main.count("RepOver();"), end.count("RepOver();")), (1, 1))
        self.assertEqual(main.count('"bot_stop 1");'), 1)  # StartRep's, before a rep (none left at a rep's end)
        self.assertNotIn('"bot_stop 1"', end)


if __name__ == "__main__":
    unittest.main()
