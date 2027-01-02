"""tools/peekserver/e2e.py's sandbox: what it patches into the temp dir and when the coach logs the session
(the rest: test_peek_e2e.py)."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from contextlib import ExitStack
from datetime import date
from pathlib import Path
from unittest import mock

from coach import (
    aborting,
    cs2ctl,
    drillplan,
    gui_data,
    history,
    ledger,
    lockdays,
    peekreplay,
    peekserver,
    recording,
    serverdrills,
    sessionreview,
    skipped,
    today,
)
from coach import practice as P

REPO = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("peekserver_e2e_sandbox", REPO / "tools" / "peekserver" / "e2e.py")
E2E = importlib.util.module_from_spec(_SPEC)
# Run as a script, the repo root is not on sys.path: the harness puts it there itself.
with mock.patch.object(sys, "path", [p for p in sys.path if Path(p or ".").resolve() != REPO]):
    _SPEC.loader.exec_module(E2E)


def spot(weapon: str, health: int | None, label: str = "") -> dict:
    return {"label": label, "me": {"weapon": weapon}, "killer": {"health": health}}


class TempTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)


class SandboxTest(TempTest):
    def test_state_patched_into_the_temp_dir_until_closed(self) -> None:
        real = self.tmp / "tracker.json"
        real.write_text('{"settings": {"start_date": "2026-01-01"}, "sessions": []}')
        box = self.tmp / "box"
        box.mkdir()
        spots = [spot("weapon_ak47", 50)]
        (box / "peeks").mkdir()
        peekreplay.replay_file("de_dust2", box / "peeks").write_text(json.dumps(spots))
        active = P.ACTIVE
        with mock.patch.object(gui_data, "DATA", real), mock.patch.object(lockdays, "owed", lambda: {date.today().isoformat(): 0}), ExitStack() as stack:
            with mock.patch.object(cs2ctl, "cs2_running", lambda: False), ExitStack() as fair:  # he isn't playing
                E2E.sandbox(fair, box, {}, 7)
                self.assertFalse(set(peekserver.IDLE) & set(peekserver.unit_command("de_dust2")))  # his own server: first in line
                self.assertIn("--property=CPUWeight=10000", peekserver.unit_command("de_dust2"))
            # he plays; on the stack, so the sandbox's own patch is undone first (a with block would undo it at once)
            stack.enter_context(mock.patch.object(cs2ctl, "cs2_running", lambda: True))
            E2E.sandbox(stack, box, {"folder": box / "peeks", "wins_needed": 1}, 7)
            self.assertEqual((P.ACTIVE, gui_data.DATA, ledger.LEDGER, peekserver.MARK),
                             (box / "active.json", box / "tracker.json", box / "ledger.json", box / "peekserver.json"))
            self.assertEqual((box / "tracker.json").read_text(), real.read_text())  # the real plan settings
            self.assertEqual((P._launch({}), P._advance("peeks"), today.minutes_for("peeks")), ("e2e", None, 7))
            self.assertEqual(P._input_logs(0), [box / "inputs.csv.gz"])
            self.assertTrue(cs2ctl.cs2_running())
            self.assertEqual(aborting.STAMP, box / "aborted")  # its end aborts no start of his
            self.assertIsNone(lockdays.owed())  # a drill starts on a day he has already paid too
            # his history, Claude's reviews, the video and his drill demos stay out of it
            self.assertEqual((history.HISTORY, recording.DRILL_DEMOS), (box / "history.jsonl", box / "drill_demos"))
            self.assertEqual((sessionreview.queue({"ended": 999}), recording.start({"drill": "peeks"}), recording.stop()), (False, None, None))
            self.assertEqual(peekserver.unit_command("de_dust2")[-len(peekserver.args("de_dust2")) - 3:][:3],
                             peekserver.IDLE)  # idle priority next to his CS2
            f = serverdrills.write_session("peeks", "de_dust2", "sid", 7, dest=box / "srv")
            body = json.loads(f.read_text())
            staged = spots + [spots[0] | {"id": "e2e-skip", "label": spots[0]["label"] + skipped.SKIP_ME}]  # its bot !skips it
            self.assertEqual((body["test"], body["wins_needed"], body["spots"]), (True, 1, [s | {"limit": 73.1} for s in staged]))
        self.assertEqual(P.ACTIVE, active)  # patches end with the stack

    def test_no_real_tracker_no_copy(self) -> None:
        box = self.tmp / "box"
        box.mkdir()
        with mock.patch.object(gui_data, "DATA", self.tmp / "missing.json"), ExitStack() as stack:
            E2E.sandbox(stack, box, {}, 8)
            self.assertFalse((box / "tracker.json").exists())

    def test_a_drill_off_the_plan_plays_on_its_server_in_its_e2e(self) -> None:
        real, maps = gui_data.DRILLS, {}
        for drill in ("flow", "spray", "xhair"):
            with ExitStack() as stack:
                E2E.sandbox(stack, self.tmp, {}, 1, drill=drill)
                d = next(d for d in drillplan.read(gui_data.DRILLS)["drills"] if d["id"] == drill)
                self.assertEqual((d["launch"]["server"], d["score"]), (True, "log"))
                self.assertEqual(E2E.metric(drill), {"flow": "tap_pct", "spray": "hits_first10", "xhair": "gate_runs"}[drill])
            self.assertEqual(gui_data.DRILLS, real)
            maps[drill] = d["launch"]
        self.assertEqual(maps["spray"]["maps"], maps["spray"]["plugin_maps"])
        self.assertEqual(maps["xhair"]["maps"], [serverdrills.DRILLS["xhair"].selftest.map])
        self.assertIsNone(E2E._C.off_plan(self.tmp, "flow"))  # on the plan: its drills.json as it is

    def test_the_coach_logs_only_once_the_plugin_ended_it(self) -> None:
        done = mock.Mock(return_value=True)
        with mock.patch.object(P, "_complete", done), ExitStack() as stack:
            E2E.sandbox(stack, self.tmp, {}, 1)
            self.assertFalse(P._complete({}, {"log": {"ended": None}}))  # its few test minutes in, the plugin on
            self.assertFalse(P._complete({}, {}))
            done.assert_not_called()
            ev = {"log": {"ended": "complete"}, "active_min": 1, "need_min": 8}
            self.assertTrue(P._complete({}, ev))  # complete: the coach's own rules (short, cleared grace) as before
            done.assert_called_once_with({}, ev)

    def test_a_timeup_takes_the_minutes_the_coach_counted(self) -> None:
        """The plugin's test clock is game time, 4x: its timeup came minutes before the coach's 8 wall
        minutes (289 s of waiting after "timeup" on a failing nades run, 437 s on trade)."""
        done = mock.Mock(return_value=True)
        a = {"drill": "nades", "minutes": 8}
        with mock.patch.object(P, "_complete", done), ExitStack() as stack:
            E2E.sandbox(stack, self.tmp, {}, 8)
            ev = {"log": {"ended": "timeup"}, "active_min": 2, "need_min": 8}
            after = {"verified": True, "active_min": 2, "need_min": 2}
            with mock.patch.object(P, "_save_active") as save, mock.patch.object(P, "evidence", return_value=after):
                self.assertTrue(P._complete(a, ev))
            self.assertEqual(a["minutes"], 2)  # the session's minutes are the ones played
            save.assert_called_once_with(a)
            done.assert_called_once_with(a, after)  # judged on the evidence with them in
            for ev in ({"log": {"ended": "timeup"}, "active_min": 8, "need_min": 8},  # all in
                       {"log": {"ended": "timeup"}, "active_min": 0, "need_min": 8}):  # no play: not made up
                done.reset_mock()
                a = {"drill": "nades", "minutes": 8}
                with mock.patch.object(P, "_save_active") as save:
                    self.assertTrue(P._complete(a, ev))
                save.assert_not_called()
                self.assertEqual(a["minutes"], 8)
                done.assert_called_once_with(a, ev)


if __name__ == "__main__":
    unittest.main()
