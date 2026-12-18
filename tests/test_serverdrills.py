"""coach.serverdrills (the registry, session files, evidence) and coach.launch's way onto a
server drill. Nothing is started: Steam, CS2 and the server are faked.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import ClassVar
from unittest import mock

from coach import launch, peekreplay, peekserver, peektest, serverdrills


class RegistryTest(unittest.TestCase):
    def test_peeks_is_the_peek_replay_plugin(self) -> None:
        sd = serverdrills.get("peeks")
        self.assertEqual((sd.id, sd.plugin, sd.client_cfg), ("peeks", "PeekReplay", peekreplay.CLIENT_CFG))
        self.assertIs(sd.score, peekreplay.score)
        self.assertEqual(sd.selftest.map, peektest.TEST_MAP)
        self.assertIsNone(serverdrills.get("match"))  # not a server drill
        for d in serverdrills.DRILLS.values():
            self.assertEqual(d.id, serverdrills.DRILLS[d.id].id)

    def test_test_session_and_the_drills_options(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "peeks"
            src.mkdir()
            peekreplay.replay_file("de_nuke", src).write_text('[{"label": "x"}]')
            home = Path(tmp) / "home"
            stale = home / "cs2-server/game/csgo/xhairreplay/session.json"  # another drill's last session
            stale.parent.mkdir(parents=True)
            stale.write_text("{}")
            with mock.patch.object(serverdrills, "server_home", return_value=home):
                f = serverdrills.write_session("peeks", "de_nuke", "s2", 3, test=True, folder=src, wins_needed=1)
            self.assertFalse(stale.exists())  # one drill plays at a time
            self.assertEqual(f, Path(tmp) / "home/cs2-server/game/csgo/peekreplay/session.json")
            self.assertEqual(json.loads(f.read_text()), {"id": "s2", "map": "de_nuke", "minutes": 3, "wins_needed": 1,
                                                         "lap_wins": peekreplay.LAP_WINS, "spots": [{"label": "x", "limit": 73.1}], "test": True})
            with mock.patch.object(serverdrills, "server_home", return_value=home):
                g = serverdrills.write_session("peeks", "de_nuke", "s3", 8, folder=src, lap_wins=2, plugin_minutes=3.5)
            self.assertEqual(json.loads(g.read_text()), {"id": "s3", "map": "de_nuke", "minutes": 3.5, "wins_needed": 2,
                                                         "lap_wins": 2, "spots": [{"label": "x", "limit": 73.1}]})  # the plugin's clock


    def test_a_test_session_has_its_drills_timescale(self) -> None:
        sd = serverdrills.DRILLS["peeks"]
        fast = replace(sd, session=lambda mp, **o: {}, selftest=replace(sd.selftest, timescale=4.0))
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(serverdrills.DRILLS, {"peeks": fast}):
            for test, want in [(True, {"timescale": 4.0}), (False, {})]:
                f = serverdrills.write_session("peeks", "de_nuke", "s", 3, dest=Path(tmp), test=test)
                body = json.loads(f.read_text())
                self.assertEqual({k: body[k] for k in body.keys() & {"timescale"}}, want)
        with mock.patch.dict(serverdrills.DRILLS, {"peeks": replace(sd, selftest=None)}):
            self.assertEqual(serverdrills._timescale("peeks"), 1.0)
        self.assertEqual(serverdrills.DRILLS["nades"].selftest.timescale, 4.0)


def peeks_with(**kw: object) -> mock._patch:
    """The registry with the peeks entry changed (its maps, its client cfg)."""
    return mock.patch.dict(serverdrills.DRILLS, {"peeks": replace(serverdrills.DRILLS["peeks"], **kw)})


class TargetTest(unittest.TestCase):
    DRILL: ClassVar[dict] = {"id": "peeks", "launch": {"maps": ["de_mirage", "de_dust2"], "exec": "cs2coach_peeks_{map}", "server": True}}

    def test_server_drill_connects_to_the_local_server(self) -> None:
        with peeks_with(maps=lambda ms: ["de_dust2"]), \
                mock.patch.object(launch.peekserver, "usable", lambda drill: drill == "peeks"), \
                mock.patch.object(launch, "cfg_ready", return_value=True), \
                mock.patch.object(launch, "_sessions_of", return_value=[]), \
                mock.patch.object(launch.peekserver, "password", return_value="s3cret"):
            t = launch.target(self.DRILL)
        self.assertEqual((t["map"], t["server"], t["exec"]), ("de_dust2", "peeks", None))
        self.assertEqual(launch.commands(t["cmd"]),
                         ["exec cs2coach_peekreplay", "password s3cret", f"connect 127.0.0.1:{peekserver.PORT}"])

    def test_server_target_joins_through_steams_connect_url(self) -> None:
        t = {"server": "peeks", "cmd": "exec x; password p; connect 127.0.0.1:27115"}
        url = f"steam://connect/127.0.0.1:{peekserver.PORT}/s3cret"
        with mock.patch.object(launch.peekserver, "password", return_value="s3cret"), \
                mock.patch.object(launch.cs2ctl, "cs2_running", return_value=True), \
                mock.patch.object(launch.subprocess, "Popen") as po:
            self.assertEqual(launch.launch(t), "steam")  # CS2 up: the URL at once, retried by the join
        self.assertEqual(po.call_args_list[0][0][0][-1], url)
        self.assertEqual(po.call_args_list[1][0][0][-2:], ["--join", "peeks"])
        with mock.patch.object(launch.peekserver, "password", return_value="s3cret"), \
                mock.patch.object(launch.cs2ctl, "cs2_running", return_value=False), \
                mock.patch.object(launch.cs2ctl, "cs2_window", return_value="1"), \
                mock.patch.object(launch, "CONNECT_DELAY", 0), \
                mock.patch.object(launch.serverdrills, "ready_session", return_value=None), \
                mock.patch.object(launch.shutil, "which", return_value=None), \
                mock.patch.object(launch.threading, "Thread", side_effect=lambda target, args, daemon: mock.Mock(
                    start=lambda: target(*args))), \
                mock.patch.object(launch.subprocess, "Popen") as po:
            self.assertEqual(launch.launch(t), "launched")  # no systemd-run: the join in a thread
        first, second = (c[0][0] for c in po.call_args_list)
        self.assertIn("-applaunch", first)
        self.assertNotIn("+connect", first)  # CS2 ignores it at launch
        self.assertEqual(first[-2:], ["+exec", "cs2coach_peekreplay"])
        self.assertEqual(second[-1], url)

    def test_the_join_outlives_the_caller(self) -> None:
        """The lock's `--start` CLI exits at once: the join runs in a scope of its own."""
        t = {"server": "peeks", "cmd": "exec x; password p; connect 127.0.0.1:27115"}
        with mock.patch.object(launch.peekserver, "password", return_value="s3cret"), \
                mock.patch.object(launch.cs2ctl, "cs2_running", return_value=False), \
                mock.patch.object(launch.shutil, "which", return_value="/usr/bin/x"), \
                mock.patch.object(launch.threading, "Thread") as thread, \
                mock.patch.object(launch.subprocess, "Popen") as po:
            self.assertEqual(launch.launch(t), "launched")
        thread.assert_not_called()
        join = po.call_args_list[1]
        self.assertEqual(join[0][0][:len(launch.cs2ctl.OWN_SCOPE)], launch.cs2ctl.OWN_SCOPE)
        self.assertEqual(join[0][0][-4:], ["-m", "coach.launch", "--join", "peeks"])
        self.assertNotIn("s3cret", " ".join(join[0][0]))  # the link is rebuilt in there
        self.assertEqual(join[1]["cwd"], launch.ROOT)
        self.assertTrue(join[1]["start_new_session"])

    def test_join_main(self) -> None:
        with mock.patch.object(launch.peekserver, "password", return_value="pw"), \
                mock.patch.object(launch, "_connect_when_up") as up:
            launch.main(["--join", "peeks"])
        up.assert_called_once_with(f"steam://connect/127.0.0.1:{peekserver.PORT}/pw", "peeks")
        for bad in ([], ["--join"], ["--other", "peeks"]):
            with self.assertRaises(SystemExit):
                launch.main(bad)

    def test_a_drill_without_key_binds_just_connects(self) -> None:
        with peeks_with(maps=lambda ms: ms[:1], client_cfg=None), \
                mock.patch.object(launch.peekserver, "usable", return_value=True), \
                mock.patch.object(launch, "cfg_ready") as cfg, mock.patch.object(launch, "_sessions_of", return_value=[]), \
                mock.patch.object(launch.peekserver, "password", return_value="pw"):
            t = launch.target(self.DRILL)
            with mock.patch.object(launch.cs2ctl, "cs2_running", return_value=False), \
                    mock.patch.object(launch.threading, "Thread"), mock.patch.object(launch.subprocess, "Popen") as po:
                launch.launch(t)
        cfg.assert_not_called()
        self.assertEqual(launch.commands(t["cmd"]), ["password pw", f"connect 127.0.0.1:{peekserver.PORT}"])
        self.assertNotIn("+exec", po.call_args_list[0][0][0])

    def test_unregistered_or_dataless_drill_uses_the_console_cfg(self) -> None:
        with mock.patch.object(launch, "cfg_ready", return_value=True), \
                mock.patch.object(launch, "_sessions_of", return_value=[]), \
                mock.patch.object(launch.peekserver, "usable") as usable:
            self.assertFalse(launch.target(self.DRILL | {"id": "other"}).get("server"))  # not in the registry
            with peeks_with(maps=lambda ms: []):
                self.assertFalse(launch.target(self.DRILL).get("server"))  # no replay data for its maps
        usable.assert_not_called()

    def test_no_server_falls_back_to_the_console_cfg(self) -> None:
        with peeks_with(maps=lambda ms: ["de_dust2"]), \
                mock.patch.object(launch.peekserver, "usable", return_value=False), \
                mock.patch.object(launch, "cfg_ready", side_effect=lambda n: n.endswith("de_mirage")), \
                mock.patch.object(launch, "_sessions_of", return_value=[]):
            t = launch.target(self.DRILL)
        self.assertFalse(t.get("server"))
        self.assertEqual((t["map"], t["exec"]), ("de_mirage", "cs2coach_peeks_de_mirage"))


if __name__ == "__main__":
    unittest.main()


class ClockTest(unittest.TestCase):
    """played.json: the plugin's clock counts his active minutes, the coach's way (kuhy, 2026-12-18:
    "minutes and time should ALWAYS be counted EVERYWHERE the SAME WAY, on map ...")."""

    def test_the_running_sessions_minutes_for_its_plugin(self) -> None:
        f = serverdrills.folder("peeks") / "played.json"
        serverdrills.clock({"drill": "peeks"}, {"active_min": 3}, 600.0)  # no server: none
        serverdrills.clock({"drill": "match", "server": "s"}, {"active_min": 3}, 600.0)
        serverdrills.clock({"drill": "peeks", "server": "s"}, {"active_min": 3}, 600.0)
        self.assertFalse(f.exists())  # no folder yet: the plugin keeps its own clock
        f.parent.mkdir(parents=True)
        serverdrills.clock({"drill": "peeks", "server": "s1"}, {"active_min": 3, "this_min": True}, 630.5)
        self.assertEqual(json.loads(f.read_text()),
                         {"session": "s1", "active_min": 3, "before": 2, "minute": 10, "t": 630.5})
        serverdrills.clock({"drill": "peeks", "server": "s1"}, {"active_min": 3, "this_min": False}, 690.0)
        self.assertEqual(json.loads(f.read_text())["before"], 3)
