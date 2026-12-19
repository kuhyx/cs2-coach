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
        self.assertEqual(calls[1][calls[1].index("steam"):][:3], ["steam", "-applaunch", "730"])

    def test_cs2_that_will_not_close_is_reported(self) -> None:
        from coach.launch import PracticeError
        with self.assertRaises(PracticeError):
            self.run_launch(window=None, closes=False)

    def test_the_map_load_hook_binds_the_key(self) -> None:
        self.assertIn('bind "SCROLLLOCK" "exec cs2coach_next"', cs2ctl.HOOK_TEXT)


class AddonMapTest(unittest.TestCase):
    """Yprac prefire: an add-on to Valve's map, not a map of its own."""

    def test_an_addon_to_an_official_map_loads_that_map(self) -> None:
        d = Path(tempfile.mkdtemp())
        (d / "3267302800_000.vpk").write_bytes(b"x")
        (d / "3267302800_dir.vpk").write_bytes(_vpk_dir([
            ("vpk", "maps", "prefire_mirage"), ("vpk", "maps", "prefire_script"),
            ("cfg", "cfg/maps", "de_mirage"), ("cfg", "cfg/maps", "config"),
        ]))
        self.assertEqual(cs2ctl.vpk_map_name(d, 3267302800), "de_mirage")


class GameModeTest(unittest.TestCase):
    def target(self, launch: dict) -> dict:
        from unittest import mock

        from coach import launch as LA
        with mock.patch.object(LA, "_sessions_of", lambda drill: []):
            return LA.target({"id": "x", "launch": launch})

    def test_deathmatch_sets_the_mode_before_the_map(self) -> None:
        t = self.target({"mode": "deathmatch", "maps": ["de_dust2"], "exec": "dm"})
        self.assertEqual(t["cmd"], "game_type 1; game_mode 2; map de_dust2")
        self.assertEqual(t["mode"], "deathmatch")

    def test_official_maps_default_to_casual(self) -> None:
        self.assertEqual(self.target({"maps": ["de_mirage"]})["cmd"], "game_type 0; game_mode 0; map de_mirage")

    def peeks(self, in_cs2: list[str], in_repo: list[str]) -> tuple[Path, Path]:
        cfg, root = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (root / "data" / "peeks").mkdir(parents=True)
        for m in in_cs2:
            (cfg / f"cs2coach_peeks_{m}.cfg").write_text("// old\n")
        for m in in_repo:
            (root / "data" / "peeks" / f"cs2coach_peeks_{m}.cfg").write_text("// new\n")
        return cfg, root

    def peek_target(self, cfg: Path, root: Path) -> dict:
        from unittest import mock

        from coach import launch as LA
        with mock.patch.object(cs2ctl, "cfg_dir", lambda: cfg), mock.patch.object(LA, "ROOT", root):
            return self.target({"maps": ["de_mirage", "de_dust2", "de_inferno"], "exec": "cs2coach_peeks_{map}"})

    def test_exec_takes_the_picked_map(self) -> None:
        t = self.peek_target(*self.peeks(["de_mirage"], []))
        self.assertEqual((t["map"], t["exec"]), ("de_mirage", "cs2coach_peeks_de_mirage"))

    def test_per_map_cfg_skips_maps_without_one_and_deploys_from_the_repo(self) -> None:
        cfg, root = self.peeks([], ["de_dust2"])
        t = self.peek_target(cfg, root)
        self.assertEqual((t["map"], t["exec"]), ("de_dust2", "cs2coach_peeks_de_dust2"))
        self.assertEqual((cfg / "cs2coach_peeks_de_dust2.cfg").read_text(), "// new\n")

    def test_per_map_cfg_with_no_map_ready_refuses(self) -> None:
        from coach.launch import PracticeError
        with self.assertRaises(PracticeError) as e:
            self.peek_target(*self.peeks([], []))
        self.assertEqual(e.exception.code, "nocfg")

    def test_a_cold_start_passes_each_command(self) -> None:
        from unittest import mock

        from coach import launch as LA
        got: list = []
        with mock.patch.object(cs2ctl, "cs2_running", lambda: False), \
                mock.patch.object(LA.subprocess, "Popen", lambda a, **k: got.append(a)):
            LA.launch({"cmd": "game_type 1; game_mode 2; map de_dust2", "exec": "dm"})
        args = got[0][got[0].index("steam"):]
        self.assertEqual(args[5:], ["+game_type", "1", "+game_mode", "2", "+map", "de_dust2", "+exec", "dm"])
        self.assertEqual(got[0][:3], ["systemd-run", "--user", "--scope"])  # not in the GUI's cgroup


def test_demo_open_sees_a_dem_file_in_cs2s_fds(tmp_path, monkeypatch) -> None:
    import os
    import subprocess
    pids: list[str] = []
    monkeypatch.setattr(cs2ctl.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout="\n".join(pids)))
    assert cs2ctl.demo_open() is False  # no CS2
    monkeypatch.setattr(cs2ctl.cs2procs, "_cmdline", lambda pid: b"cs2")  # a gone pid still listed by pgrep
    pids[:] = ["999999999", str(os.getpid())]  # one gone, one this process
    assert cs2ctl.demo_open() is False
    real = os.readlink
    monkeypatch.setattr(cs2ctl.os, "readlink", lambda p: (_ for _ in ()).throw(OSError()) if p.name == "0" else real(p))
    with open(tmp_path / "match730.dem", "w"):
        assert cs2ctl.demo_open() is True
