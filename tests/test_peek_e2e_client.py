"""tools/peekserver/e2e_client.py, the live harness with the real CS2 client and a mock coach,
with everything it drives faked: no server, no CS2, no systemd, no desktop input.
"""
from __future__ import annotations

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from unittest import mock

from coach import cs2ctl, gui_data, launch, ledger, peekreplay, peekserver, serverdrills
from coach import practice as P

REPO = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("peekserver_e2e_client", REPO / "tools" / "peekserver" / "e2e_client.py")
EC = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(EC)


def done(code: int = 0) -> mock.Mock:
    return mock.Mock(returncode=code)


class TempTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)


class RefusalTest(TempTest):
    def refusal(self, cs2: bool, guard: bool, active: bool) -> str | None:
        if active:
            (self.tmp / "active.json").write_text("{}")
        with mock.patch.object(EC, "REAL_RUNNING", return_value=cs2), \
                mock.patch.object(EC.subprocess, "run", return_value=done(0 if guard else 3)) as run, \
                mock.patch.object(P, "ACTIVE", self.tmp / "active.json"), \
                mock.patch.object(EC.E2E, "lock_refusal", return_value=self.coming) as lock:
            why = EC.refusal(600)
        if not (cs2 or guard or active):
            lock.assert_called_once_with(600)
        if not cs2:
            self.assertEqual(run.call_args.args[0], ["systemctl", "--user", "is-active", "--quiet", EC.GUARD_UNIT])
        return why

    def test_cs2_running_kuhy_may_be_playing(self) -> None:
        self.assertIn("CS2 is running", self.refusal(True, True, True))

    def test_the_lock_is_up(self) -> None:
        self.assertIn("lock is up", self.refusal(False, True, True))

    def test_a_session_runs(self) -> None:
        self.assertIn("session is running", self.refusal(False, False, True))

    coming = None

    def test_all_clear(self) -> None:
        self.assertIsNone(self.refusal(False, False, False))

    def test_a_lock_coming_inside_the_run(self) -> None:
        self.coming = "the CS2 lock may come at 11:00"
        self.assertEqual(self.refusal(False, False, False), self.coming)


class HelpersTest(TempTest):
    def test_digest_of_a_file_and_of_none(self) -> None:
        f = self.tmp / "ledger.json"
        self.assertEqual(EC.digest(f), "missing")
        f.write_text("{}")
        self.assertEqual(len(EC.digest(f)), 40)

    def test_screenshot_of_the_whole_desktop(self) -> None:
        with mock.patch.object(EC, "SHOTS", self.tmp / "shots"), mock.patch.object(EC.subprocess, "run") as run:
            EC.screenshot("end")
        self.assertTrue((self.tmp / "shots").is_dir())
        self.assertEqual(run.call_args.args[0], ["import", "-window", "root", str(self.tmp / "shots" / "end.png")])

    def test_fire_focuses_cs2_then_clicks(self) -> None:
        with mock.patch.object(EC.subprocess, "run") as run:
            EC.fire("42")
        self.assertEqual(run.call_args.args[0], ["xdotool", "windowactivate", "--sync", "42", "click", "1"])

    def test_fire_can_hold_the_button(self) -> None:
        with mock.patch.object(EC.subprocess, "run") as run:
            EC.fire("42", 1.5)
        self.assertEqual(run.call_args.args[0], ["xdotool", "windowactivate", "--sync", "42",
                                                 "mousedown", "1", "sleep", "1.5", "mouseup", "1"])

    def test_joined_reads_the_plugins_ready_file(self) -> None:
        with mock.patch.object(serverdrills, "folder", return_value=self.tmp):
            self.assertFalse(EC.joined("spray", "sid"))  # no file yet
            (self.tmp / "ready.json").write_text("{")
            self.assertFalse(EC.joined("spray", "sid"))
            (self.tmp / "ready.json").write_text(json.dumps({"session": "sid", "joined": False}))
            self.assertFalse(EC.joined("spray", "sid"))
            (self.tmp / "ready.json").write_text(json.dumps({"session": "old", "joined": True}))
            self.assertFalse(EC.joined("spray", "sid"))
            (self.tmp / "ready.json").write_text(json.dumps({"session": "sid", "joined": True}))
            self.assertTrue(EC.joined("spray", "sid"))
            self.assertEqual(serverdrills.ready_session("spray"), "sid")
            (self.tmp / "ready.json").write_text("[]")  # not an object
            self.assertIsNone(serverdrills.ready_session("spray"))

    def test_units(self) -> None:
        with mock.patch.object(EC.subprocess, "run", return_value=done(0)) as run:
            self.assertTrue(EC._unit_active("u"))
            EC._unit("stop", "u")
        self.assertEqual(run.call_args.args[0], ["systemctl", "--user", "stop", "u"])


class StandInTest(unittest.TestCase):
    def test_fires_only_once_a_rep_is_over_and_stops_at_the_last_line(self) -> None:
        rep = {"result": "lost"}
        rows = [[], [rep], [rep], [rep], [rep, {"event": "timeup"}]]
        wids = ["7", None, "7", "7"]
        p = EC.StandIn("peeks", "sid")
        with mock.patch.object(EC, "FIRE_S", 0), mock.patch.object(serverdrills, "rows", side_effect=rows) as rs, \
                mock.patch.object(cs2ctl, "cs2_window", side_effect=wids), \
                mock.patch.object(EC, "joined", return_value=False), \
                mock.patch.object(EC, "screenshot") as shot, mock.patch.object(EC, "fire") as fire:
            p.run()
        self.assertEqual(fire.call_args_list, [mock.call("7", 0)] * 2)  # not before the first rep, not without a window
        shot.assert_called_once_with("first-shot")
        self.assertEqual(p.shots, 2)
        rs.assert_called_with("peeks", "sid")

    def test_spray_holds_the_button_once_he_joined(self) -> None:
        rows = [[], [], [], [{"event": "timeup"}]]
        clock = iter([100.0, 103.0, 106.0, 109.0])  # joined at 100; 103 is too soon, then JOIN_S later
        p = EC.StandIn("spray", "sid")
        with mock.patch.object(EC, "FIRE_S", 0), mock.patch.object(serverdrills, "rows", side_effect=rows), \
                mock.patch.object(cs2ctl, "cs2_window", return_value="7"), \
                mock.patch.object(EC, "joined", return_value=True), \
                mock.patch.object(EC.time, "time", side_effect=lambda: next(clock)), \
                mock.patch.object(EC, "screenshot"), mock.patch.object(EC, "fire") as fire:
            p.run()
        self.assertEqual(fire.call_args_list, [mock.call("7", 1.5)] * 2)

    def test_stop(self) -> None:
        p = EC.StandIn("peeks", "sid")
        p.stop()
        with mock.patch.object(serverdrills, "rows") as rows:
            p.run()
        rows.assert_not_called()


class SandboxTest(TempTest):
    def test_the_real_parts_come_back(self) -> None:
        box = self.tmp / "box"
        box.mkdir()
        with mock.patch.object(gui_data, "DATA", self.tmp / "none.json"), ExitStack() as stack:
            (box / "peeks").mkdir()
            peekreplay.replay_file("de_dust2", box / "peeks").write_text('[{"label": "x"}]')
            EC.sandbox(stack, box, {"folder": box / "peeks", "wins_needed": 1}, 3)
            self.assertIs(P._launch, launch.launch)
            self.assertIs(cs2ctl.cs2_running, EC.REAL_RUNNING)
            self.assertEqual(ledger.LEDGER, box / "ledger.json")
            body = json.loads(serverdrills.write_session("peeks", "de_dust2", "sid", 3, dest=box / "srv").read_text())
        self.assertEqual((body.get("test"), body["wins_needed"], body["spots"]), (None, 1, [{"label": "x"}]))


class PlayTest(unittest.TestCase):
    def test_no_server_returns_at_once(self) -> None:
        a = {"server": None, "map": "de_dust2", "how": "launched"}
        with mock.patch.object(P, "start", return_value=a), mock.patch.object(EC, "StandIn") as si:
            self.assertEqual(EC.play("peeks", 60, say=lambda s: None), (a, 0))
        si.assert_not_called()

    def test_ticks_while_the_stand_in_plays(self) -> None:
        said: list[str] = []
        r1 = {"spot": 0, "result": "lost", "engage": "his shot", "secs": 3.0}
        r2 = {"event": "timeup"}
        active = mock.Mock(exists=mock.Mock(side_effect=[True, True, False]))
        player = mock.Mock(shots=5)
        with mock.patch.object(P, "start", return_value={"server": "sid", "map": "de_dust2", "how": "launched"}), \
                mock.patch.object(P, "ACTIVE", active), mock.patch.object(P, "on_gsi"), \
                mock.patch.object(P, "tick") as tick, mock.patch.object(EC, "StandIn", return_value=player) as si, \
                mock.patch.object(serverdrills, "rows", side_effect=[[r1], [r1, r2]]), \
                mock.patch.object(EC.time, "sleep"), mock.patch.object(EC, "screenshot") as shot:
            self.assertEqual(EC.play("peeks", 600, say=said.append)[1], 5)
        si.assert_called_once_with("peeks", "sid")
        player.start.assert_called_once_with()
        player.stop.assert_called_once_with()
        shot.assert_called_once_with("end")
        self.assertEqual(tick.call_count, 2)
        self.assertEqual(said[1:], ['  {"spot": 0, "result": "lost", "engage": "his shot", "secs": 3.0}',
                                    '  {"event": "timeup"}'])


class ChecksTest(TempTest):
    def test_a_played_logged_session_passes(self) -> None:
        a = {"server": "sid", "date": "2026-12-15"}
        rows = [{"result": "lost"}, {"event": "timeup"}]
        (self.tmp / "tracker.json").write_text(json.dumps({"sessions": [{"drill": "peeks", "date": "2026-12-15"}]}))
        with mock.patch.object(serverdrills, "rows", return_value=rows):
            out = EC.checks("peeks", a, self.tmp, True, True, 3, "h", "h", True)
        self.assertTrue(all(ok for _, ok in out), out)

    def test_nothing_happened_and_minutes_leaked(self) -> None:
        out = EC.checks("peeks", {}, self.tmp, False, False, 0, "h", "other", False)
        self.assertFalse(any(ok for _, ok in out))


class MainTest(TempTest):
    def setUp(self) -> None:
        super().setUp()
        self.run = mock.Mock(return_value=done(0))
        src = self.tmp / "src"
        src.mkdir()
        (src / f"replay_{peekreplay.TEST_MAP}.json").write_text(json.dumps([{"me": {"weapon": "weapon_ak47"}, "killer": {}}]))
        self.box = self.tmp / "box"
        self.box.mkdir()
        for p in [mock.patch.object(EC.subprocess, "run", self.run), mock.patch.object(EC, "refusal", return_value=None),
                  mock.patch.object(P, "ACTIVE", self.tmp / "active.json"),
                  mock.patch.object(gui_data, "DATA", self.tmp / "no-tracker.json"),
                  mock.patch.object(ledger, "LEDGER", self.tmp / "real-ledger.json"),
                  mock.patch.object(serverdrills, "folder", return_value=self.tmp / "srv"),
                  mock.patch.object(peekreplay, "replay_file", lambda mp, folder=src: folder / f"replay_{mp}.json"),
                  mock.patch.object(peekserver, "running", return_value=False),
                  mock.patch.object(peekserver, "stop"), mock.patch.object(cs2ctl, "quit_cs2", return_value=True),
                  mock.patch.object(EC.tempfile, "mkdtemp", return_value=str(self.box))]:
            p.start()
            self.addCleanup(p.stop)

    def main(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with redirect_stdout(out):
            rc = EC.main(list(argv))
        return rc, out.getvalue()

    def test_refused(self) -> None:
        with mock.patch.object(EC, "refusal", return_value="not now"):
            self.assertEqual(self.main(), (2, "not now\n"))
        self.run.assert_not_called()

    def test_plugin_build_failure(self) -> None:
        self.run.return_value = done(1)
        self.assertEqual(self.main()[0], 1)

    def test_a_full_run_pauses_the_recorder_and_cleans_up(self) -> None:
        a = {"server": "sid", "date": "2026-12-15"}

        def play(drill: str, timeout: float) -> tuple[dict, int]:
            self.assertEqual((drill, timeout), ("peeks", 2 * 60 + 300))
            P.ACTIVE.write_text("{}")  # left behind: aborted
            return a, 4

        with mock.patch.object(EC, "play", side_effect=play), mock.patch.object(P, "abort") as abort, \
                mock.patch.object(EC.E2E, "cleanup") as cleanup, \
                mock.patch.object(EC, "checks", return_value=[("ok", True), ("bad", False)]) as checks:
            rc, out = self.main("--minutes", "2")
        self.assertEqual(rc, 1)
        self.assertIn("PASS ok\nFAIL bad\n", out)
        abort.assert_called_once_with()
        cleanup.assert_called_once_with("peeks", "sid")
        self.assertEqual(checks.call_args.args[3:], (False, True, 4, "missing", "missing", True))
        units = [c.args[0] for c in self.run.call_args_list if c.args[0][0] == "systemctl"]
        self.assertEqual([u[2] for u in units], ["is-active", "stop", "start"])
        self.assertFalse(self.box.exists())

    def test_recorder_off_stays_off(self) -> None:
        self.run.side_effect = lambda cmd, **kw: done(3 if cmd[0] == "systemctl" else 0)
        with mock.patch.object(EC, "play", return_value=({}, 0)), \
                mock.patch.object(EC, "checks", return_value=[("ok", True)]):
            self.assertEqual(self.main()[0], 0)
        self.assertEqual([c.args[0][2] for c in self.run.call_args_list if c.args[0][0] == "systemctl"],
                         ["is-active"])


if __name__ == "__main__":
    unittest.main()
