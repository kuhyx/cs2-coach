"""Workshop map names from downloaded items (single .vpk and split packages)."""
from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

from coach import cs2ctl


def _vpk_dir(files: list[tuple[str, str, str]]) -> bytes:
    """A minimal VPK v2 directory listing `files` as (extension, folder, name)."""
    tree = b""
    by_ext: dict[str, dict[str, list[str]]] = {}
    for ext, folder, name in files:
        by_ext.setdefault(ext, {}).setdefault(folder, []).append(name)
    for ext, folders in by_ext.items():
        tree += ext.encode() + b"\0"
        for folder, names in folders.items():
            tree += folder.encode() + b"\0"
            for n in names:
                tree += n.encode() + b"\0" + struct.pack("<IHHIIH", 0, 0, 0, 0, 0, 0xFFFF)
            tree += b"\0"
        tree += b"\0"
    tree += b"\0"
    return struct.pack("<IIIIIII", 0x55AA1234, 2, len(tree), 0, 0, 0, 0) + tree


class WorkshopMapTest(unittest.TestCase):
    def setUp(self) -> None:
        self.d = Path(tempfile.mkdtemp())

    def test_split_package_reads_the_nested_map(self) -> None:
        (self.d / "3070244462_000.vpk").write_bytes(b"x")
        (self.d / "3070244462_dir.vpk").write_bytes(_vpk_dir([
            ("vtex_c", "materials", "wall"),
            ("vpk", "maps", "aim_botz_3dsky"),
            ("vpk", "maps", "aim_botz"),
            ("txt", "maps", "aim_botz"),
        ]))
        self.assertEqual(cs2ctl.vpk_map_name(self.d, 3070244462), "aim_botz")

    def test_single_vpk_is_the_map(self) -> None:
        (self.d / "recoil_master.vpk").write_bytes(b"x")
        self.assertEqual(cs2ctl.vpk_map_name(self.d, 3100869952), "recoil_master")

    def test_split_package_without_a_map_is_unknown(self) -> None:
        (self.d / "1_000.vpk").write_bytes(b"x")
        (self.d / "1_dir.vpk").write_bytes(b"not a vpk")
        self.assertIsNone(cs2ctl.vpk_map_name(self.d, 1))

    def test_not_downloaded(self) -> None:
        self.assertIsNone(cs2ctl.vpk_map_name(self.d / "missing", 1))


if __name__ == "__main__":
    unittest.main()


class LaunchWhileRunningTest(unittest.TestCase):
    """CS2 already open, no netcon (Linux): never ask the player to close it."""

    def setUp(self) -> None:
        from unittest import mock
        self.mock = mock
        self.d = Path(tempfile.mkdtemp())
        self.t = {"cmd": "map_workshop 3070244462 aim_botz", "exec": "warmup"}

    def run_launch(self, *, window: str | None, closes: bool = True) -> tuple[str, list]:
        from coach import launch as LA
        calls: list = []
        m = self.mock
        with m.patch.object(cs2ctl, "cfg_dir", lambda: self.d), \
                m.patch.object(cs2ctl, "cs2_running", lambda: True), \
                m.patch.object(cs2ctl, "netcon", lambda cmds: False), \
                m.patch.object(cs2ctl, "cs2_window", lambda: window), \
                m.patch.object(cs2ctl, "quit_cs2", lambda: calls.append("quit") or closes), \
                m.patch.object(cs2ctl.subprocess, "run",
                               lambda a, **k: calls.append(a) or m.Mock(returncode=0, stdout="")), \
                m.patch.object(LA.subprocess, "Popen", lambda a, **k: calls.append(a)):
            return LA.launch(self.t), calls

    def test_the_bound_key_loads_the_map_in_cs2(self) -> None:
        how, calls = self.run_launch(window="42")
        self.assertEqual(how, "hotkey")
        self.assertIn("map_workshop 3070244462 aim_botz", (self.d / cs2ctl.NEXT_CFG).read_text())
        self.assertEqual(calls[0][:4], ["xdotool", "windowactivate", "--sync", "42"])
        self.assertEqual(calls[0][-1], cs2ctl.NEXT_KEY)

    def test_no_cs2_window_restarts_cs2_into_the_drill(self) -> None:
        how, calls = self.run_launch(window=None)
        self.assertEqual(how, "launched")
        self.assertEqual(calls[0], "quit")
        self.assertEqual(calls[1][:3], ["steam", "-applaunch", "730"])

    def test_cs2_that_will_not_close_is_reported(self) -> None:
        from coach.launch import PracticeError
        with self.assertRaises(PracticeError):
            self.run_launch(window=None, closes=False)

    def test_the_map_load_hook_binds_the_key(self) -> None:
        self.assertIn('bind "SCROLLLOCK" "exec cs2coach_next"', cs2ctl.HOOK_TEXT)
