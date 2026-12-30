"""coach.cs2ctl: CS2 window/process control, session hook, GSI cfg, netcon, Workshop state.

Every subprocess, socket and path is mocked or points into a temp dir: no real X input,
no real CS2/Steam process is touched and nothing is written into the real CS2 cfg folder.
"""
from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import cs2ctl


def done(returncode: int = 0, stdout: str = "") -> mock.Mock:
    return mock.Mock(returncode=returncode, stdout=stdout)


class CfgDirTest(unittest.TestCase):
    def test_cfg_dir_under_the_cs2_install(self) -> None:
        with mock.patch.object(cs2ctl, "cs2_dir", lambda: Path("/x/cs2")):
            self.assertEqual(cs2ctl.cfg_dir(), Path("/x/cs2/game/csgo/cfg"))

    def test_no_cs2_no_cfg_dir(self) -> None:
        with mock.patch.object(cs2ctl, "cs2_dir", lambda: None):
            self.assertIsNone(cs2ctl.cfg_dir())

    def test_switch_map_without_cs2_is_not_tried(self) -> None:
        run = mock.Mock()
        with mock.patch.object(cs2ctl, "cfg_dir", lambda: None), mock.patch.object(cs2ctl.subprocess, "run", run):
            self.assertFalse(cs2ctl.switch_map("map de_dust2"))
        run.assert_not_called()

    def test_switch_map_with_no_window_writes_the_cfg_only(self) -> None:
        d = Path(tempfile.mkdtemp())
        with mock.patch.object(cs2ctl, "cfg_dir", lambda: d), mock.patch.object(cs2ctl, "cs2_window", lambda: None):
            self.assertFalse(cs2ctl.switch_map("map de_dust2"))
        self.assertIn("map de_dust2\n", (d / cs2ctl.NEXT_CFG).read_text())

    def test_session_cfg_without_cs2(self) -> None:
        with mock.patch.object(cs2ctl, "cfg_dir", lambda: Path(tempfile.mkdtemp()) / "missing"):
            self.assertIsNone(cs2ctl.set_session_cfg("warmup"))

    def test_session_cfg_sets_and_clears_the_drill(self) -> None:
        d = Path(tempfile.mkdtemp())
        (d / cs2ctl.HOOK_CFG).write_text("// someone else's\n")
        with mock.patch.object(cs2ctl, "cfg_dir", lambda: d):
            self.assertEqual(cs2ctl.set_session_cfg("warmup"), d / cs2ctl.SESSION_CFG)
            self.assertEqual((d / cs2ctl.HOOK_CFG).read_text(), cs2ctl.HOOK_TEXT)
            self.assertTrue((d / cs2ctl.SESSION_CFG).read_text().endswith("exec warmup\n"))
            cs2ctl.set_session_cfg(None)
        self.assertNotIn("exec", (d / cs2ctl.SESSION_CFG).read_text().split("\n", 1)[1])


class WindowTest(unittest.TestCase):
    def window(self, pid: str | None, found: dict[str, str], visible: bool = True) -> tuple[str | None, list]:
        calls: list = []

        def run(args, **_k):
            calls.append(args)
            return done(stdout=found.get(args[-1], ""))
        with mock.patch.object(cs2ctl, "_cs2_pid", lambda: pid), mock.patch.object(cs2ctl.subprocess, "run", run):
            return cs2ctl.cs2_window(visible), calls

    def test_window_of_the_cs2_process_wins(self) -> None:
        win, calls = self.window("777", {"777": "10\n11\n"})
        self.assertEqual(win, "11")
        self.assertEqual(calls, [["xdotool", "search", "--onlyvisible", "--pid", "777"]])

    def test_hidden_on_another_workspace_still_found_when_asked(self) -> None:
        win, calls = self.window("777", {"777": "12\n"}, visible=False)
        self.assertEqual(win, "12")
        self.assertEqual(calls, [["xdotool", "search", "--pid", "777"]])  # no --onlyvisible

    def test_no_process_falls_back_to_the_exact_class(self) -> None:
        win, calls = self.window(None, {"^cs2$": "42\n"})
        self.assertEqual(win, "42")
        self.assertEqual(calls[0][-2:], ["--classname", "^cs2$"])

    def test_no_window(self) -> None:
        self.assertEqual(self.window("777", {})[0], None)

    def test_xdotool_missing(self) -> None:
        with mock.patch.object(cs2ctl, "_cs2_pid", lambda: None), \
                mock.patch.object(cs2ctl.subprocess, "run", side_effect=OSError("no xdotool")):
            self.assertIsNone(cs2ctl.cs2_window())

    def test_cs2_pid_from_pgrep(self) -> None:
        with mock.patch.object(cs2ctl.cs2procs, "_pgrep", return_value=["123", "456"]), \
                mock.patch.object(cs2ctl.cs2procs, "_cmdline", lambda p: b"cs2coachclip" if p == "123" else b"cs2"):
            self.assertEqual(cs2ctl._cs2_pid(), "456")  # 123 is the clip recorder's
        with mock.patch.object(cs2ctl.subprocess, "run", return_value=done(1, "")):
            self.assertIsNone(cs2ctl._cs2_pid())

    def test_cs2_running(self) -> None:
        with mock.patch.object(cs2ctl.cs2procs, "his", return_value=["5"]):
            self.assertTrue(cs2ctl.cs2_running())
        with mock.patch.object(cs2ctl.cs2procs, "his", return_value=[]):  # none, or only the clip one
            self.assertFalse(cs2ctl.cs2_running())


class QuitTest(unittest.TestCase):
    def quit(self, running: list[bool], wait_s: float = 20.0) -> tuple[bool, list, list]:
        calls: list = []
        sleeps: list = []
        clock = iter(range(10_000))
        with mock.patch.object(cs2ctl.subprocess, "run", lambda a, **k: calls.append(a)), \
                mock.patch.object(cs2ctl, "cs2_running", side_effect=running), \
                mock.patch.object(cs2ctl, "time", mock.Mock(time=lambda: next(clock), sleep=sleeps.append)):
            return cs2ctl.quit_cs2(wait_s), calls, sleeps

    def test_closes_on_sigterm(self) -> None:
        ok, calls, sleeps = self.quit([True, False])
        self.assertTrue(ok)
        self.assertEqual(calls, [["pkill", "-TERM", "-x", "cs2"]])
        self.assertEqual(sleeps, [0.5])

    def test_sigkill_after_the_wait(self) -> None:
        ok, calls, sleeps = self.quit([False], wait_s=0)
        self.assertTrue(ok)
        self.assertEqual(calls[-1], ["pkill", "-KILL", "-x", "cs2"])
        self.assertEqual(sleeps, [1])

    def test_still_running_after_sigkill(self) -> None:
        ok, _, _ = self.quit([True] * 3, wait_s=2)
        self.assertFalse(ok)


class GsiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        data = self.tmp / "data"
        for name, val in (("DATA", data), ("GSI_TOKEN", data / "gsi_token")):
            p = mock.patch.object(cs2ctl, name, val)
            p.start()
            self.addCleanup(p.stop)

    def test_token_is_made_once_and_private(self) -> None:
        tok = cs2ctl.gsi_token()
        self.assertGreater(len(tok), 20)
        self.assertEqual(cs2ctl.gsi_token(), tok)
        self.assertEqual((self.tmp / "data" / "gsi_token").stat().st_mode & 0o777, 0o600)

    def test_cfg_text_carries_token_and_port(self) -> None:
        text = cs2ctl.gsi_cfg_text()
        self.assertIn(f'"token" "{cs2ctl.gsi_token()}"', text)
        self.assertIn(f"127.0.0.1:{cs2ctl.GUI_PORT}/api/gsi", text)
        self.assertIn('"player_weapons" "1"', text)  # the gun in his hands (official deathmatch)
        self.assertIn('"throttle"  "0.1"', text)  # a post between a click and his death (coach.dmlate)

    def test_auth(self) -> None:
        self.assertTrue(cs2ctl.gsi_auth_ok({"auth": {"token": cs2ctl.gsi_token()}}))
        self.assertFalse(cs2ctl.gsi_auth_ok({"auth": {"token": "nope"}}))
        self.assertFalse(cs2ctl.gsi_auth_ok({}))

    def test_install_gsi(self) -> None:
        cs2 = self.tmp / "cs2"
        cfg = cs2 / "game" / "csgo" / "cfg"
        cfg.mkdir(parents=True)
        with mock.patch.object(cs2ctl, "cs2_dir", lambda: cs2):
            dest = cs2ctl.install_gsi()
            self.assertEqual(dest, cfg / cs2ctl.GSI_CFG)
            self.assertEqual(dest.read_text(), cs2ctl.gsi_cfg_text())
            with mock.patch.object(Path, "write_text") as w:  # unchanged: not rewritten
                cs2ctl.install_gsi()
            w.assert_not_called()
        with mock.patch.object(cs2ctl, "cs2_dir", lambda: None):
            self.assertIsNone(cs2ctl.install_gsi())


class NetconTest(unittest.TestCase):
    def test_sends_one_command_per_line(self) -> None:
        sock = mock.MagicMock()
        conn = mock.MagicMock()
        conn.__enter__.return_value = sock
        with mock.patch.object(cs2ctl.socket, "create_connection", return_value=conn) as cc, \
                mock.patch.object(cs2ctl, "time", mock.Mock()):
            self.assertTrue(cs2ctl.netcon(["map de_dust2", "exec dm"]))
        self.assertEqual(cc.call_args.args[0], ("127.0.0.1", cs2ctl.NETCON_PORT))
        self.assertEqual([c.args[0] for c in sock.sendall.call_args_list], [b"map de_dust2\n", b"exec dm\n"])

    def test_no_netcon(self) -> None:
        with mock.patch.object(cs2ctl.socket, "create_connection", side_effect=ConnectionRefusedError):
            self.assertFalse(cs2ctl.netcon(["quit"]))

    def bind(self, tables: dict[str, list[str]]) -> str | None:
        d = Path(tempfile.mkdtemp())
        for name, rows in tables.items():
            (d / name).write_text("  sl  local_address rem_address   st\n" + "".join(r + "\n" for r in rows))
        with mock.patch.object(cs2ctl, "Path", lambda p: d / Path(p).name):
            return cs2ctl.netcon_bind()

    def test_bind_from_proc_net(self) -> None:
        port = f"{cs2ctl.NETCON_PORT:04X}"
        self.assertEqual(self.bind({"tcp": [f"0: 0100007F:{port} 00000000:0000 0A"]}), "127.0.0.1")
        self.assertEqual(self.bind({"tcp": [f"0: 00000000:{port} 00000000:0000 0A"]}), "0.0.0.0")
        # tcp missing; a connected (01) socket on the port is no listener; tcp6 listens
        six = f"00000000000000000000000000000000:{port}"
        self.assertEqual(self.bind({"tcp6": [f"0: 0100007F:{port} 0100007F:1234 01", f"1: {six} 0:0 0A"]}),
                         "00000000000000000000000000000000")
        self.assertIsNone(self.bind({"tcp": ["0: 0100007F:0050 00000000:0000 0A"]}))


class WorkshopStateTest(unittest.TestCase):
    def test_subscribed_and_downloaded(self) -> None:
        lib1, lib2 = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        w1 = lib1 / "steamapps" / "workshop"
        (w1 / "content" / "730" / "123").mkdir(parents=True)
        (w1 / "content" / "730" / "123" / "aim_botz.vpk").write_bytes(b"x")
        (w1 / "appworkshop_730.acf").write_text('"WorkshopItemsInstalled"\n{\n "123"\n {\n }\n}\n')
        with mock.patch.object(cs2ctl, "library_folders", lambda: [lib1, lib2]):
            self.assertEqual(cs2ctl.workshop_dirs(), [w1, lib2 / "steamapps" / "workshop"])
            self.assertEqual(cs2ctl.workshop_state(123), {"id": 123, "subscribed": True, "map": "aim_botz"})
            self.assertEqual(cs2ctl.workshop_state(9), {"id": 9, "subscribed": False, "map": None})

    def test_truncated_split_package_is_unknown(self) -> None:
        d = Path(tempfile.mkdtemp())
        (d / "5_000.vpk").write_bytes(b"x")
        head = struct.pack("<IIIIIII", 0x55AA1234, 2, 0, 0, 0, 0, 0) + b"vpk\0maps\0aim\0"
        (d / "5_dir.vpk").write_bytes(head)  # entry data cut off: struct.error
        self.assertIsNone(cs2ctl.vpk_map_name(d, 5))
        (d / "5_dir.vpk").write_bytes(head[:-1])  # no terminating NUL: ValueError
        self.assertIsNone(cs2ctl.vpk_map_name(d, 5))

    def test_v1_directory(self) -> None:
        d = Path(tempfile.mkdtemp())
        (d / "6_000.vpk").write_bytes(b"x")
        tree = b"vpk\0maps\0aim\0" + struct.pack("<IHHIIH", 0, 0, 0, 0, 0, 0xFFFF) + b"\0\0\0"
        (d / "6_dir.vpk").write_bytes(struct.pack("<III", 0x55AA1234, 1, len(tree)) + tree)
        self.assertEqual(cs2ctl.vpk_map_name(d, 6), "aim")


class SteamTest(unittest.TestCase):
    def test_steam_in_its_own_scope_when_possible(self) -> None:
        with mock.patch("shutil.which", return_value="/usr/bin/systemd-run"):
            self.assertEqual(cs2ctl.steam(["-silent"]), [*cs2ctl.OWN_SCOPE, "steam", "-silent"])
        with mock.patch("shutil.which", return_value=None):
            self.assertEqual(cs2ctl.steam(["-silent"]), ["steam", "-silent"])

    def test_open_workshop_page(self) -> None:
        with mock.patch("shutil.which", return_value=None), \
                mock.patch.object(cs2ctl.subprocess, "Popen") as popen:
            cs2ctl.open_workshop_page(3070244462)
        self.assertEqual(popen.call_args.args[0], ["steam", "steam://url/CommunityFilePage/3070244462"])
        self.assertTrue(popen.call_args.kwargs["start_new_session"])


if __name__ == "__main__":
    unittest.main()
