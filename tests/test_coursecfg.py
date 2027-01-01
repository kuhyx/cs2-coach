"""coach.coursecfg and the prefire cfg. CS2, netcon and the key press are faked."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import coursecfg, cs2ctl, drillplan, gui_data
from coach.paths import ROOT

A = {"exec": "prefire", "started": 100.0}


class SendTest(unittest.TestCase):
    def send(self, a: dict, t: float, netcon: bool = False) -> tuple[bool, list[str]]:
        sent: list[str] = []
        with mock.patch.object(cs2ctl, "netcon", lambda cmds: sent.extend(cmds) or netcon), \
                mock.patch.object(cs2ctl, "switch_map", lambda cmd: sent.append(f"key {cmd}") or True):
            return coursecfg.send(a, t), sent

    def test_the_course_cfg_is_pressed_in_once_the_map_settled(self) -> None:
        self.assertEqual(self.send(A, 105.0), (False, []))
        self.assertEqual(self.send(A, 120.0), (True, ["exec prefire", "key exec prefire"]))
        self.assertEqual(self.send(A, 120.0, netcon=True), (True, ["exec prefire"]))

    def test_other_cfgs_only_by_netcon(self) -> None:
        self.assertEqual(self.send(A | {"exec": "coachlog"}, 100.0), (False, ["exec coachlog"]))


class PrefireCfgTest(unittest.TestCase):
    def test_the_drill_runs_it_and_it_keeps_the_log(self) -> None:
        d = next(d for d in drillplan.read(gui_data.DRILLS)["drills"] if d["id"] == "xhair")
        self.assertEqual(d["launch"]["exec"], "prefire")
        lines = (ROOT / "cfg" / "prefire.cfg").read_text().splitlines()
        self.assertLess(lines.index("exec coachlog"), lines.index("mp_free_armor 2"))
        self.assertIn("custom_bot_difficulty 0", lines)

    def test_setting_the_session_cfg_copies_the_repo_cfg_into_cs2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            with mock.patch.object(cs2ctl, "cfg_dir", return_value=d):
                cs2ctl.set_session_cfg("prefire")
                cs2ctl.set_session_cfg("prefire")  # there already
                cs2ctl.set_session_cfg("cs2coach_peeks_de_dust2")  # not a repo cfg
            self.assertEqual((d / "prefire.cfg").read_text(), (ROOT / "cfg" / "prefire.cfg").read_text())
            self.assertFalse((d / "cs2coach_peeks_de_dust2.cfg").exists())
