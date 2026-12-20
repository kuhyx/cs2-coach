"""coach.launch: a server drill starts on its own server when that is usable, else on its workshop map.
The server, CS2 and Steam are faked; nothing is started."""
from __future__ import annotations

import unittest
from unittest import mock

from coach import launch, peekserver, serverdrills


class LaunchTest(unittest.TestCase):
    DRILL = {"id": "xhair", "launch": {"workshop": [{"id": 1, "map": "aim_botz"}], "exec": "coachlog",
                                       "maps": ["de_dust2"], "server": True}}

    def target(self, usable: bool) -> dict:
        with mock.patch.object(launch, "_sessions_of", return_value=[]), \
                mock.patch.dict(serverdrills.DRILLS, {"xhair": serverdrills.DRILLS["xhair"].__class__(
                    **{**serverdrills.DRILLS["xhair"].__dict__, "maps": lambda ms: ms})}), \
                mock.patch.object(peekserver, "usable", return_value=usable), \
                mock.patch.object(peekserver, "connect_cmd", return_value="connect x"), \
                mock.patch.object(launch, "cfg_ready", return_value=True), \
                mock.patch.object(launch.cs2ctl, "workshop_state", return_value={"subscribed": True, "map": "aim_botz"}):
            return launch.target(self.DRILL)

    def test_server_first_then_the_workshop(self) -> None:
        t = self.target(True)
        self.assertEqual((t["server"], t["map"], t["cmd"]), ("xhair", "de_dust2", "exec cs2coach_xhair; connect x"))
        t = self.target(False)
        self.assertEqual((t.get("server"), t["map"], t["cmd"], t["exec"]),
                         (None, "aim_botz", "map_workshop 1 aim_botz", "coachlog"))
