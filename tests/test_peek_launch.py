"""coach.launch edge cases (Workshop maps, cfg folder, CS2 already running) and coach.peekreplay's
small helpers and coach.serverdrills' folders and result lines. Steam, CS2 and netcon are faked; nothing is started.
"""
from __future__ import annotations

import io
import itertools
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from coach import launch, peekreplay, serverdrills

WS_DRILL = {"id": "strafe", "launch": {"workshop": [{"id": 42}], "exec": "warmup"}}


class CfgReadyTest(unittest.TestCase):
    def test_no_cs2_install_is_left_to_the_launch(self) -> None:
        with mock.patch.object(launch.cs2ctl, "cfg_dir", return_value=None):
            self.assertTrue(launch.cfg_ready("anything"))
        with mock.patch.object(launch.cs2ctl, "cfg_dir", return_value=Path("/nonexistent/cfg")):
            self.assertTrue(launch.cfg_ready("anything"))


class WorkshopTargetTest(unittest.TestCase):
    def target(self, state: dict) -> tuple[launch.PracticeError, mock.Mock]:
        page = mock.Mock()
        with mock.patch.object(launch, "_sessions_of", return_value=[]), \
                mock.patch.object(launch.cs2ctl, "workshop_state", return_value=state), \
                mock.patch.object(launch.cs2ctl, "open_workshop_page", page), \
                self.assertRaises(launch.PracticeError) as cm:
            launch.target(WS_DRILL)
        return cm.exception, page

    def test_not_subscribed_opens_the_workshop_page(self) -> None:
        e, page = self.target({"subscribed": False, "map": None})
        self.assertEqual((e.code, e.detail), ("subscribe", 42))
        page.assert_called_once_with(42)

    def test_subscribed_but_not_downloaded_yet(self) -> None:
        e, page = self.target({"subscribed": True, "map": None})
        self.assertEqual((e.code, e.detail), ("downloading", 42))
        page.assert_not_called()


class LaunchRunningTest(unittest.TestCase):
    def test_nothing_to_load_just_binds_netcon(self) -> None:
        with mock.patch.object(launch.cs2ctl, "cs2_running", return_value=True), \
                mock.patch.object(launch.cs2ctl, "netcon_bind", side_effect=[True, False]):
            self.assertEqual(launch.launch({"cmd": None}), "netcon")
            self.assertEqual(launch.launch({"cmd": ""}), "running")

    def test_netcon_runs_the_commands(self) -> None:
        sent: list[list[str]] = []
        with mock.patch.object(launch.cs2ctl, "cs2_running", return_value=True), \
                mock.patch.object(launch.cs2ctl, "netcon", lambda cmds: sent.append(cmds) or True), \
                mock.patch.object(launch.cs2ctl, "switch_map") as sw, \
                mock.patch.object(launch.subprocess, "Popen") as po:
            self.assertEqual(launch.launch({"cmd": "game_type 0; map de_dust2"}), "netcon")
        self.assertEqual(sent, [["game_type 0", "map de_dust2"]])
        sw.assert_not_called()
        po.assert_not_called()

    def test_connect_gives_up_when_cs2_never_shows(self) -> None:
        clock = itertools.chain([0.0, 0.0, 100.0, 300.0], itertools.repeat(300.0))  # logging reads the clock too
        with mock.patch.object(launch.time, "time", lambda: next(clock)), \
                mock.patch.object(launch.time, "sleep") as sleep, \
                mock.patch.object(launch.cs2ctl, "cs2_window", return_value=None) as win, \
                mock.patch.object(launch.cs2ctl, "cs2_running", return_value=False), \
                mock.patch.object(launch, "_steam_url") as url:
            launch._connect_when_up("steam://connect/x")
        win.assert_called_with(visible=False)  # a CS2 on a workspace not shown counts
        self.assertEqual([c[0][0] for c in sleep.call_args_list], [2, 2])
        url.assert_not_called()

    def test_a_running_cs2_with_no_window_found_still_joins(self) -> None:
        clock = itertools.chain([0.0, 0.0, 0.0, 50.0, 50.0, 95.0, 95.0], itertools.repeat(95.0))
        with mock.patch.object(launch.time, "time", lambda: next(clock)), \
                mock.patch.object(launch.time, "sleep") as sleep, \
                mock.patch.object(launch.cs2ctl, "cs2_window", return_value=None), \
                mock.patch.object(launch.cs2ctl, "cs2_running", return_value=True) as running, \
                mock.patch.object(launch, "_join") as join:
            launch._connect_when_up("steam://connect/x", "peeks")
        running.assert_called_once()  # seen once is enough
        join.assert_called_once_with("steam://connect/x", "peeks")
        self.assertEqual(sleep.call_args_list[-1][0][0], launch.CONNECT_DELAY)

    def test_join_sends_again_until_the_plugin_sees_the_player(self) -> None:
        clock = itertools.chain([0.0, 0.0, 50.0, 100.0, 100.0], itertools.repeat(100.0))
        with mock.patch.object(launch.time, "time", lambda: next(clock)), mock.patch.object(launch.time, "sleep"), \
                mock.patch.object(launch.cs2ctl, "cs2_running", return_value=True), \
                mock.patch.object(launch.serverdrills, "ready_session", return_value="sid"), \
                mock.patch.object(launch.serverdrills, "joined", side_effect=[False, False, False, True]) as joined, \
                mock.patch.object(launch, "_steam_url") as url:
            launch._join("steam://connect/127.0.0.1:1/pw", "peeks")
        self.assertEqual(url.call_count, 2)
        joined.assert_called_with("peeks", "sid")

    def test_join_gives_up_after_its_tries(self) -> None:
        with mock.patch.object(launch, "JOIN_WAIT_S", -1), mock.patch.object(launch.cs2ctl, "cs2_running", return_value=True), \
                mock.patch.object(launch.serverdrills, "ready_session", return_value="sid"), \
                mock.patch.object(launch.serverdrills, "joined", return_value=False) as joined, \
                mock.patch.object(launch, "_steam_url") as url, self.assertLogs(launch.log) as logs:
            launch._join("steam://connect/127.0.0.1:1/pw", "peeks")
        self.assertEqual(url.call_count, launch.JOIN_TRIES)
        self.assertEqual(joined.call_count, launch.JOIN_TRIES)  # asked before each link
        self.assertNotIn("pw", "".join(logs.output))

    def test_join_sends_nothing_once_in(self) -> None:
        with mock.patch.object(launch.serverdrills, "ready_session", return_value="sid"), \
                mock.patch.object(launch.serverdrills, "joined", return_value=True), \
                mock.patch.object(launch, "_steam_url") as url:
            launch._join("steam://connect/127.0.0.1:1/pw", "peeks")
        url.assert_not_called()


class ReplayHelpersTest(unittest.TestCase):
    def test_on_top_of_me_has_no_direction(self) -> None:
        f = {"t": 0.0, "me": [5.0, 5.0, 0.0, 0.0, 0.0], "killer": [5.2, 5.0, 64.0, 90.0, 0.0]}
        self.assertIsNone(peekreplay._off(f))
        self.assertEqual(peekreplay.reaction([f], 0.0), peekreplay.REACT_MIN)  # no flick seen: held

    def test_shot_before_the_recording_uses_the_default(self) -> None:
        f = {"t": 1.0, "me": [500.0, 0.0, 0.0, 0.0, 0.0], "killer": [0.0, 0.0, 64.0, 90.0, 0.0]}
        self.assertEqual(peekreplay.reaction([f], 0.0), peekreplay.REACT_DEFAULT)

    def test_a_trace_needs_two_frames(self) -> None:
        f = {"t": 0.0, "me": [500.0, 0.0, 0.0, 0.0, 0.0], "killer": [0.0, 0.0, 64.0, 90.0, 0.0]}
        s = {"mine": "A", "theirs": "B", "count": 1, "duel": {"trace": {"frames": [f]}}}
        self.assertIsNone(peekreplay.replay_spot(s))
        self.assertIsNone(peekreplay.replay_spot(s | {"duel": {}}))

    def test_drill_folder_under_the_server_home(self) -> None:
        with mock.patch.dict(os.environ, {"CS2COACH_SERVER_HOME": "/srv/x"}):
            self.assertEqual(serverdrills.folder("peeks"), Path("/srv/x/cs2-server/game/csgo/peekreplay"))
        with mock.patch.dict(os.environ, {"CS2COACH_SERVER_HOME": "", "XDG_DATA_HOME": "/xdg"}):
            self.assertEqual(serverdrills.server_home(), Path("/xdg/cs2-coach"))

    def test_rows_without_a_results_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(serverdrills.rows("peeks", "s1", Path(tmp)), [])
            (Path(tmp) / "results.jsonl").write_text('not json\n[1]\n{"session": "s2"}\n'
                                                     + json.dumps({"session": "s1", "won": True}) + "\n")
            self.assertEqual(serverdrills.rows("peeks", "s1", Path(tmp)), [{"session": "s1", "won": True}])

    def test_main_prints_the_written_files(self) -> None:
        out = io.StringIO()
        with mock.patch.object(peekreplay, "write", return_value=[Path("/x/replay_de_dust2.json")]), \
                redirect_stdout(out):
            peekreplay.main()
        self.assertEqual(out.getvalue(), "/x/replay_de_dust2.json\n")


if __name__ == "__main__":
    unittest.main()
