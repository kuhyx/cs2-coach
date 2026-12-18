"""coach.peekserver: install state, build match, the systemd unit's start/stop and readiness.

systemd-run, systemctl and pgrep are never run: subprocess.run is faked; the server's
folder (serverdrills.server_home) and its mark file live in a temp dir.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import peekserver, serverdrills


def acf(path: Path, build: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'"AppState"\n{{\n\t"appid"\t\t"730"\n\t"buildid"\t\t"{build}"\n}}\n')


def done(rc: int) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], rc)


class ServerBase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.run = mock.Mock(return_value=done(0))
        for p in [mock.patch.object(serverdrills, "server_home", lambda: self.tmp / "home"),
                  mock.patch.object(peekserver, "MARK", self.tmp / "data" / "peekserver.json"),
                  mock.patch.object(peekserver, "SECRET", self.tmp / "data" / "peekserver.secret"),
                  mock.patch.object(peekserver.subprocess, "run", self.run)]:
            p.start()
            self.addCleanup(p.stop)


class InstallTest(ServerBase):
    def test_paths_live_in_the_server_folder(self) -> None:
        root = self.tmp / "home" / "cs2-server"
        self.assertEqual(peekserver.server_root(), root)
        self.assertEqual(peekserver.console_log(), root / "game/csgo/addons/metamod/console.log")
        self.assertEqual(peekserver.plugin("peeks"),
                         root / "game/csgo/addons/counterstrikesharp/plugins/PeekReplay/PeekReplay.dll")

    def test_installed_needs_binary_and_plugin(self) -> None:
        self.assertFalse(peekserver.installed("peeks"))
        peekserver.binary().parent.mkdir(parents=True)
        peekserver.binary().touch()
        self.assertFalse(peekserver.installed("peeks"))  # the server alone: no plugin yet
        peekserver.plugin("peeks").parent.mkdir(parents=True)
        peekserver.plugin("peeks").touch()
        self.assertTrue(peekserver.installed("peeks"))

    def test_current_compares_client_and_server_builds(self) -> None:
        cs2 = self.tmp / "steam" / "steamapps" / "common" / "Counter-Strike Global Offensive"
        acf(self.tmp / "steam" / "steamapps" / "appmanifest_730.acf", "100")
        server_acf = peekserver.server_root() / "steamapps" / "appmanifest_730.acf"
        with mock.patch.object(peekserver, "cs2_dir", return_value=cs2):
            self.assertTrue(peekserver.current())  # no server build known: assume yes
            acf(server_acf, "100")
            self.assertTrue(peekserver.current())
            acf(server_acf, "99")
            self.assertFalse(peekserver.current())  # an older server refuses the newer client
        with mock.patch.object(peekserver, "cs2_dir", return_value=None):
            self.assertTrue(peekserver.current())  # no client install: the connect will tell

    def test_usable_or_update_in_the_background(self) -> None:
        upd = mock.Mock()
        with mock.patch.object(peekserver, "installed", lambda drill: drill == "peeks"), \
                mock.patch.object(peekserver, "current", return_value=True), \
                mock.patch.object(peekserver, "update_async", upd):
            self.assertTrue(peekserver.usable("peeks"))
        upd.assert_not_called()
        for inst, cur in ((False, True), (True, False)):
            with mock.patch.object(peekserver, "installed", lambda drill, inst=inst: inst), \
                    mock.patch.object(peekserver, "current", return_value=cur), \
                    mock.patch.object(peekserver, "update_async", upd):
                self.assertFalse(peekserver.usable("peeks"))
        self.assertEqual(upd.call_count, 2)

    def test_update_runs_install_sh_in_its_own_unit(self) -> None:
        with mock.patch.object(peekserver.shutil, "which", return_value="/usr/bin/systemd-run"), \
                mock.patch.object(peekserver, "_active", return_value=False), \
                mock.patch.object(peekserver, "running", return_value=False):
            peekserver.update_async()
        cmd = self.run.call_args[0][0]
        self.assertEqual(cmd[:3], ["systemd-run", "--user", f"--unit={peekserver.UPDATE_UNIT}"])
        self.assertEqual(cmd[-1], str(peekserver.INSTALL))

    def test_no_update_without_systemd_or_while_busy(self) -> None:
        for which, active, running in ((None, False, False), ("x", True, False), ("x", False, True)):
            with mock.patch.object(peekserver.shutil, "which", return_value=which), \
                    mock.patch.object(peekserver, "_active", return_value=active), \
                    mock.patch.object(peekserver, "running", return_value=running):
                peekserver.update_async()
        self.run.assert_not_called()  # no systemd, an update already running, or the server is up

    def test_active_and_running_ask_systemd_and_pgrep(self) -> None:
        self.assertTrue(peekserver._active(peekserver.UNIT))
        self.assertEqual(self.run.call_args[0][0], ["systemctl", "--user", "is-active", "--quiet", peekserver.UNIT])
        self.assertTrue(peekserver.running())
        self.assertEqual(self.run.call_args[0][0], ["pgrep", "-x", peekserver.SRV_NAME])  # not the client's cs2
        self.run.return_value = done(3)
        self.assertFalse(peekserver._active(peekserver.UNIT))
        self.assertFalse(peekserver.running())


class LifecycleTest(ServerBase):
    def test_start_stops_the_old_one_and_marks_the_new(self) -> None:
        with mock.patch.object(peekserver, "stop") as stop:
            self.assertTrue(peekserver.start("peeks", "de_dust2"))
        stop.assert_called_once_with(force=True)
        cmds = [c[0][0] for c in self.run.call_args_list]
        self.assertEqual(cmds[0], ["systemctl", "--user", "reset-failed", peekserver.UNIT])
        self.assertEqual(cmds[1][0], "systemd-run")
        mark = json.loads(peekserver.MARK.read_text())
        self.assertEqual((mark["drill"], mark["map"]), ("peeks", "de_dust2"))

    def test_start_refused_by_systemd_run(self) -> None:
        self.run.side_effect = [done(0), done(1)]
        with mock.patch.object(peekserver, "stop"):
            self.assertFalse(peekserver.start("peeks", "de_dust2"))
        self.assertFalse(peekserver.MARK.exists())

    def test_wait_ready_until_the_plugin_reports(self) -> None:
        sleep = mock.Mock()
        with mock.patch.object(serverdrills, "ready", side_effect=[False, True]) as ready, \
                mock.patch.object(peekserver, "_active", return_value=True), \
                mock.patch.object(peekserver.time, "sleep", sleep):
            self.assertTrue(peekserver.wait_ready("peeks", "s1", poll=0.5))
        sleep.assert_called_once_with(0.5)
        ready.assert_called_with("peeks", "s1")

    def test_wait_ready_gives_up_when_the_unit_died_or_time_is_up(self) -> None:
        with mock.patch.object(serverdrills, "ready", return_value=False), \
                mock.patch.object(peekserver, "_active", return_value=False):
            self.assertFalse(peekserver.wait_ready("peeks", "s1"))
            self.assertFalse(peekserver.wait_ready("peeks", "s1", timeout=0))

    def test_stop_with_mark_or_forced(self) -> None:
        peekserver.MARK.parent.mkdir()
        peekserver.MARK.write_text("{}")
        peekserver.stop()
        self.assertEqual(self.run.call_args[0][0], ["systemctl", "--user", "stop", peekserver.UNIT])
        self.assertFalse(peekserver.MARK.exists())
        self.run.reset_mock()
        peekserver.stop(force=True)  # no mark: forced anyway
        self.run.assert_called_once()

    def test_a_server_whose_demo_ended_is_killed_not_shut_down(self) -> None:
        # its SIGTERM shutdown crashed in CounterStrikeSharp's runtime (kuhy 2026-12-18: "fix it")
        peekserver.MARK.parent.mkdir()
        peekserver.MARK.write_text("{}")
        with mock.patch.object(peekserver, "end_demo", return_value=True), \
                mock.patch.object(peekserver, "demo_done", return_value=True):
            peekserver.stop()
        self.assertEqual([c[0][0] for c in self.run.call_args_list],
                         [["systemctl", "--user", "kill", "--signal=SIGKILL", peekserver.UNIT],
                          ["systemctl", "--user", "stop", peekserver.UNIT]])

    def test_a_demo_not_yet_written_out_is_not_killed(self) -> None:
        # killed in the second of "demo stopped", the e2e's demo kept no frame (2026-12-18)
        peekserver.MARK.parent.mkdir()
        peekserver.MARK.write_text("{}")
        with mock.patch.object(peekserver, "end_demo", return_value=True), \
                mock.patch.object(peekserver, "demo_done", return_value=False):
            peekserver.stop()
        self.assertEqual([c[0][0] for c in self.run.call_args_list], [["systemctl", "--user", "stop", peekserver.UNIT]])

    def test_demo_done_waits_for_the_engine_to_write_the_demo_out(self) -> None:
        log = peekserver.console_log()
        self.assertFalse(peekserver.demo_done())  # no console: no telling
        log.parent.mkdir(parents=True)
        log.write_text("Host activate: Loading (de_dust2)\n")
        self.assertTrue(peekserver.demo_done())  # no demo started: nothing to write out
        rec = '[HLTV Server] Recording SourceTV replay from HLTVServerAsync:\nplaydemo a.dem\n'
        done = '[HLTV Server] Completed SourceTV demo "a.dem":\n'
        log.write_text(rec)
        with mock.patch.object(peekserver.time, "sleep", side_effect=lambda s: log.write_text(rec + done)) as sleep:
            self.assertTrue(peekserver.demo_done())  # written out a poll later
        sleep.assert_called_once()
        log.write_text(rec + done + rec)  # an earlier demo's line does not count
        self.assertFalse(peekserver.demo_done(wait=0.05, poll=0.01))

    def test_end_demo_asks_the_plugin_before_the_stop(self) -> None:
        self.assertFalse(peekserver.end_demo())  # no mark: no drill to ask
        peekserver.MARK.parent.mkdir()
        peekserver.MARK.write_text(json.dumps({"drill": "peeks"}))
        flag = serverdrills.folder("peeks") / "stop.json"
        flag.parent.mkdir(parents=True)
        with mock.patch.object(peekserver, "running", return_value=False):
            self.assertFalse(peekserver.end_demo())  # nothing up: nothing to end
        self.assertFalse(flag.exists())
        with mock.patch.object(peekserver, "running", return_value=True), \
                mock.patch.object(peekserver.time, "sleep", side_effect=lambda s: flag.unlink()):
            self.assertTrue(peekserver.end_demo())  # the plugin took the file: demo ended
        with mock.patch.object(peekserver, "running", return_value=True):
            self.assertFalse(peekserver.end_demo(wait=0.05, poll=0.01))  # no answer: stopped anyway
        self.assertFalse(flag.exists())

    def test_end_demo_needs_no_answer_once_the_plugin_ended_the_session(self) -> None:
        peekserver.MARK.parent.mkdir()
        peekserver.MARK.write_text(json.dumps({"drill": "peeks"}))
        d = serverdrills.folder("peeks")
        d.mkdir(parents=True)
        self.assertFalse(peekserver.ended("peeks"))  # no session
        (d / "session.json").write_text(json.dumps({"id": "s1"}))
        (d / "results.jsonl").write_text(json.dumps({"session": "s1", "result": "won"}) + "\n"
                                          + json.dumps({"session": "s0", "event": "timeup"}) + "\n")
        self.assertFalse(peekserver.ended("peeks"))  # another session's end
        with (d / "results.jsonl").open("a") as f:
            f.write(json.dumps({"session": "s1", "event": "timeup"}) + "\n")
        with mock.patch.object(peekserver, "running", return_value=True), \
                mock.patch.object(peekserver.time, "sleep") as sleep:
            self.assertTrue(peekserver.end_demo())  # its demo ended with that row: no wait for an answer
        sleep.assert_not_called()
        self.assertFalse((d / "stop.json").exists())

    def test_args_run_gotv_for_the_demo(self) -> None:
        a = peekserver.args("de_dust2")
        self.assertEqual(a[a.index("+tv_enable") + 1], "1")
        self.assertEqual(a[a.index("+tv_delay") + 1], "0")
        self.assertEqual(a[a.index("-maxplayers") + 1], "5")  # GOTV takes a slot


if __name__ == "__main__":
    unittest.main()
