"""tools/peekserver/e2e.py, the live end-to-end harness, with everything it drives faked:
no server, no install.sh, no CS2. Its sandbox, play loop, cleanup and main (its checks, the
demo and the lock: test_peek_e2e_checks.py).
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from coach import (
    cs2ctl,
    gui_data,
    history,
    ledger,
    peekreplay,
    peekserver,
    peektest,
    recording,
    refill,
    serverdrills,
    sessionreview,
    testserver,
    today,
    wtdata,
)
from coach import practice as P

REPO = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("peekserver_e2e", REPO / "tools" / "peekserver" / "e2e.py")
E2E = importlib.util.module_from_spec(_SPEC)
# Run as a script, the repo root is not on sys.path: the harness puts it there itself.
with mock.patch.object(sys, "path", [p for p in sys.path if Path(p or ".").resolve() != REPO]) as _path:
    _SPEC.loader.exec_module(E2E)
    _INSERTED = _path[0]


def spot(weapon: str, health: int | None, label: str = "") -> dict:
    return {"label": label, "me": {"weapon": weapon}, "killer": {"health": health}}


class TempTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)


class HelpersTest(TempTest):
    def test_puts_the_repo_root_on_sys_path(self) -> None:
        self.assertEqual((E2E.REPO, _INSERTED), (REPO, str(REPO)))

    def test_gsi_post_is_the_player_on_the_map(self) -> None:
        s = P._sample(E2E.gsi_post("de_nuke"))
        self.assertEqual((s["map"], s["phase"], s["me"]), ("de_nuke", "live", True))

    def test_clicks_every_50_ms(self) -> None:
        got = list(E2E.clicks([], 10.0, 11.0))
        self.assertEqual(sum(k == "b+" for _, k, _ in got), 20)
        self.assertEqual(got[:2], [(10.0, "b+", "1"), (10.02, "b-", "1")])

    def test_cleanup_removes_only_this_tests_session(self) -> None:
        d = self.tmp / "srv"
        d.mkdir()
        with mock.patch.object(serverdrills, "folder", lambda drill: d if drill == "peeks" else None):
            E2E.cleanup("peeks", "sid")  # no session file: nothing to do
            (d / "session.json").write_text(json.dumps({"id": "other"}))
            E2E.cleanup("peeks", "sid")
            self.assertTrue((d / "session.json").exists())  # someone else's session stays
            E2E.cleanup("peeks", None)
            (d / "session.json").write_text(json.dumps({"id": "sid"}))
            (d / "ready.json").write_text("{}")
            E2E.cleanup("peeks", "sid")
        self.assertEqual(list(d.iterdir()), [])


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
        with mock.patch.object(gui_data, "DATA", real), ExitStack() as stack:
            with mock.patch.object(cs2ctl, "cs2_running", lambda: False), ExitStack() as fair:  # he isn't playing
                E2E.sandbox(fair, box, {}, 7)
                self.assertFalse(set(peekserver.IDLE) & set(peekserver.unit_command("de_dust2")))  # its fair CPU share
            # he plays; on the stack, so the sandbox's own patch is undone first (a with block would undo it at once)
            stack.enter_context(mock.patch.object(cs2ctl, "cs2_running", lambda: True))
            E2E.sandbox(stack, box, {"folder": box / "peeks", "wins_needed": 1}, 7)
            self.assertEqual((P.ACTIVE, gui_data.DATA, ledger.LEDGER, peekserver.MARK),
                             (box / "active.json", box / "tracker.json", box / "ledger.json", box / "peekserver.json"))
            self.assertEqual((box / "tracker.json").read_text(), real.read_text())  # the real plan settings
            self.assertEqual((P._launch({}), P._advance("peeks"), today.minutes_for("peeks")), ("e2e", None, 7))
            self.assertEqual(P._input_logs(0), [box / "inputs.csv.gz"])
            self.assertTrue(cs2ctl.cs2_running())
            # his history, Claude's reviews, the video and his drill demos stay out of it
            self.assertEqual((history.HISTORY, recording.DRILL_DEMOS), (box / "history.jsonl", box / "drill_demos"))
            self.assertEqual((sessionreview.queue({"ended": 999}), recording.start(), recording.stop()), (False, None, None))
            self.assertEqual(peekserver.unit_command("de_dust2")[-len(peekserver.args("de_dust2")) - 3:][:3],
                             peekserver.IDLE)  # idle priority next to his CS2
            f = serverdrills.write_session("peeks", "de_dust2", "sid", 7, dest=box / "srv")
            body = json.loads(f.read_text())
            self.assertEqual((body["test"], body["wins_needed"], body["spots"]), (True, 1, [s | {"limit": 73.1, "nades": []} for s in spots]))
        self.assertEqual(P.ACTIVE, active)  # patches end with the stack

    def test_no_real_tracker_no_copy(self) -> None:
        box = self.tmp / "box"
        box.mkdir()
        with mock.patch.object(gui_data, "DATA", self.tmp / "missing.json"), ExitStack() as stack:
            E2E.sandbox(stack, box, {}, 8)
            self.assertFalse((box / "tracker.json").exists())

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


class MainTest(TempTest):
    def setUp(self) -> None:
        super().setUp()
        self.run = mock.Mock(return_value=mock.Mock(returncode=0))
        for p in [mock.patch.object(subprocess, "run", self.run),
                  mock.patch.object(E2E, "lock_refusal", return_value=None),
                  mock.patch.object(cs2ctl, "cs2_running", return_value=False),
                  mock.patch.object(P, "ACTIVE", self.tmp / "active.json"),
                  mock.patch.object(testserver, "sync", return_value=True),
                  mock.patch.object(wtdata, "ensure", return_value=[]),
                  mock.patch.object(testserver, "claimed", lambda: contextlib.nullcontext(testserver.FIRST)),
                  mock.patch.object(testserver, "running", return_value=False),
                  mock.patch.object(testserver, "footprint", return_value=""),
                  mock.patch.object(gui_data, "DATA", self.tmp / "no-tracker.json"),
                  mock.patch.object(serverdrills, "folder", return_value=self.tmp / "srv"),
                  mock.patch.object(peekserver, "running", return_value=False)]:
            p.start()
            self.addCleanup(p.stop)
        src = self.tmp / "src"
        src.mkdir()
        (src / f"replay_{peektest.TEST_MAP}.json").write_text(json.dumps([spot("weapon_glock", 10), spot("weapon_ak47", 90)]))
        self.box = self.tmp / "box"
        self.box.mkdir()
        p = mock.patch.object(peekreplay, "replay_file", lambda mp, folder=src: folder / f"replay_{mp}.json")
        p.start()
        self.addCleanup(p.stop)

    def main(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with mock.patch.object(E2E.tempfile, "mkdtemp", return_value=str(self.box)), redirect_stdout(out), \
                mock.patch.object(E2E.signal, "signal") as sig:
            rc = E2E.main(list(argv))
        sig.assert_any_call(E2E.signal.SIGTERM, E2E.signal.default_int_handler)
        return rc, out.getvalue()

    def test_no_live_server_to_copy(self) -> None:
        with mock.patch.object(testserver, "sync", return_value=False):
            self.assertEqual(self.main()[0], 1)
        self.run.assert_not_called()

    def test_plugin_build_failure(self) -> None:
        self.run.return_value = mock.Mock(returncode=1)
        rc, out = self.main()
        self.assertEqual((rc, out), (1, "plugin build failed\n"))
        self.assertEqual(self.run.call_args[0][0], [*E2E.BUILD, str(peekserver.INSTALL), "--plugin", "PeekReplay"])
        self.assertEqual(self.run.call_args[1]["env"]["CS2COACH_SERVER_TREE"], "test")  # the test tree only

    def test_failed_run_aborts_stops_and_reports(self) -> None:
        def play(drill: str, timeout: float) -> dict:
            self.assertEqual((drill, timeout), ("peeks", 2 * 60 + E2E.SLACK_S))
            P.ACTIVE.write_text("{}")  # the session never ended (P.ACTIVE is the sandbox's here)
            demo.write_bytes(b"demo")
            return {"server": "sid", "date": "2026-12-15", "map": "de_dust2"}
        demo = self.tmp / "cs2test_peekreplay_1.dem"
        with mock.patch.object(E2E, "play", play), mock.patch.object(P, "abort") as abort, \
                mock.patch.object(recording, "_csgo", return_value=self.tmp), \
                mock.patch.object(peekserver, "stop") as stop, \
                mock.patch.object(serverdrills, "rows", return_value=[]):
            rc, out = self.main("--minutes", "2", "--deploy")
        self.assertEqual(rc, 1)
        abort.assert_called_once_with()
        stop.assert_called_once_with(force=True)
        self.assertNotIn("deployed", out)  # failed: his server keeps its plugin
        self.assertEqual(self.run.call_count, 1)  # the test build only
        self.assertIn("FAIL the session ended (no active session left)", out)
        self.assertIn("PASS the coach stopped the server", out)
        self.assertFalse(self.box.exists())  # the temp dir is removed
        self.assertIn("FAIL GOTV recorded the session's demo", out)  # 4 bytes: a header at most
        self.assertIn("FAIL the demo can be read (demoparser2)", out)
        self.assertFalse(demo.exists())  # and the test demo

    def test_more_maps_says_another_map_is_left(self) -> None:
        def play(drill: str, timeout: float) -> dict:
            self.assertTrue(refill.more({"id": "peeks"}, "de_dust2", "2026-12-15"))
            return {"server": None}
        with mock.patch.object(E2E, "play", play), \
                mock.patch.object(E2E, "checks", return_value=[("ok", True)]) as checks, \
                mock.patch.object(P, "abort"), mock.patch.object(peekserver, "stop"):
            self.assertEqual(self.main("--more-maps"), (0, "PASS ok\n"))
        self.assertIs(checks.call_args[0][6], True)
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            self.main("--more-maps", "--drill", "xhair")

    def test_all_checks_pass_keep_the_temp_dir(self) -> None:
        csgo = self.tmp / "csgo"
        csgo.mkdir()
        demo = csgo / "cs2test_peekreplay_1.dem"

        def play(drill: str, timeout: float) -> dict:
            demo.write_bytes(b"demo")  # GOTV during the run
            self.assertEqual(timeout, peektest.MINUTES * 60 + E2E.SLACK_S)  # no --minutes: the drill's own
            # on the test server: its own tree, port and unit
            self.assertEqual((serverdrills.TREE, peekserver.PORT, peekserver.UNIT),
                             (testserver.TREE, testserver.PORT, testserver.UNIT))
            return {"server": None}
        with mock.patch.object(E2E, "play", play), mock.patch.object(recording, "_csgo", return_value=csgo), \
                mock.patch.object(E2E, "checks", return_value=[("ok", True)]) as checks, \
                mock.patch.object(P, "abort") as abort, mock.patch.object(peekserver, "stop"):
            rc, out = self.main("--spots", "1", "--keep")
        self.assertEqual((rc, out), (0, "PASS ok\n"))
        abort.assert_not_called()
        self.assertEqual(checks.call_args[0][0], "peeks")
        self.assertEqual(checks.call_args[0][3:], (True, True, [demo], False))
        self.assertTrue(demo.exists())  # --keep: the test demo too
        spots = json.loads((self.box / "peeks" / f"replay_{peektest.TEST_MAP}.json").read_text())
        self.assertEqual([s["me"]["weapon"] for s in spots], ["weapon_ak47"])  # --spots 1: the rifle


if __name__ == "__main__":
    unittest.main()


class DeployTest(MainTest):
    def passing(self, *argv: str) -> tuple[int, str]:
        with mock.patch.object(E2E, "run", return_value=[("ok", True)]):
            return self.main(*argv)

    def test_no_deploy_unless_asked(self) -> None:
        self.assertEqual(self.passing(), (0, "PASS ok\n"))
        self.assertEqual(self.run.call_count, 1)

    def test_deploy_after_all_passed_to_the_live_server(self) -> None:
        rc, out = self.passing("--deploy", "--drill", "xhair")
        self.assertEqual((rc, out.splitlines()[-1]), (0, "deployed: the live server has this XhairReplay (a drill he is playing reloads it)"))
        live = self.run.call_args
        self.assertEqual(live[0][0], [*E2E.BUILD, str(peekserver.INSTALL), "--plugin", "XhairReplay"])
        self.assertNotIn("CS2COACH_SERVER_TREE", live[1]["env"])

    def test_deploy_failure(self) -> None:
        self.run.side_effect = [mock.Mock(returncode=0), mock.Mock(returncode=1)]
        rc, out = self.passing("--deploy")
        self.assertEqual((rc, out.splitlines()[-1]), (1, "deploy failed: the live server keeps its PeekReplay"))
