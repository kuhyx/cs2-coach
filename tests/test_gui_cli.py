"""coach.paths (Steam discovery), coach.session_cli (the lock's CLI) and coach.video.

Steam lives in a temp dir; practice and systemctl are faked.
"""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from coach import paths, session_cli, video
from coach.launch import PracticeError

SID_A, SID_B = "76561198000000001", "76561198000000002"


class PathsTest(unittest.TestCase):
    def setUp(self) -> None:
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name).resolve()
        self.a, self.b = self.tmp / "steam-a", self.tmp / "steam-b"
        p = mock.patch.object(paths, "STEAM_CANDIDATES", [self.a, self.b])
        p.start()
        self.addCleanup(p.stop)

    def test_no_steam(self) -> None:
        self.a.mkdir()  # exists, but neither steamapps nor config: not a Steam root
        self.assertIsNone(paths.steam_root())
        self.assertEqual(paths.library_folders(), [])
        self.assertIsNone(paths.cs2_dir())
        self.assertIsNone(paths.steamid64())

    def test_steam_root_by_steamapps_or_config(self) -> None:
        (self.b / "config").mkdir(parents=True)
        self.assertEqual(paths.steam_root(), self.b)
        (self.a / "steamapps").mkdir(parents=True)
        self.assertEqual(paths.steam_root(), self.a)

    def test_library_folders(self) -> None:
        (self.a / "steamapps").mkdir(parents=True)
        self.assertEqual(paths.library_folders(), [self.a])
        (self.a / "steamapps" / "libraryfolders.vdf").write_text(
            f'"libraryfolders"\n{{\n "0" {{ "path"\t\t"{self.a}" }}\n "1" {{ "path" "/mnt/games/Steam" }}\n'
            f' "2" {{ "path" "/mnt/games/Steam" }}\n}}')
        self.assertEqual(paths.library_folders(), [self.a, Path("/mnt/games/Steam")])

    def test_cs2_dir(self) -> None:
        (self.a / "steamapps").mkdir(parents=True)
        lib2 = self.tmp / "lib2"
        (self.a / "steamapps" / "libraryfolders.vdf").write_text(f'"path" "{lib2}"')
        game = lib2 / "steamapps" / "common" / "Counter-Strike Global Offensive"
        (game / "game").mkdir(parents=True)
        self.assertIsNone(paths.cs2_dir())
        (game / "game" / "csgo").mkdir()
        self.assertEqual(paths.cs2_dir(), game)

    def test_steamid64(self) -> None:
        cfg = self.a / "config"
        cfg.mkdir(parents=True)
        self.assertIsNone(paths.steamid64())
        f = cfg / "loginusers.vdf"
        f.write_text('"users"\n{\n}\n')
        self.assertIsNone(paths.steamid64())
        user = '"{sid}"\n{{\n "AccountName" "x"\n "MostRecent" "{mr}"\n}}\n'
        f.write_text('"users"\n{\n' + user.format(sid=SID_A, mr=0) + user.format(sid=SID_B, mr=0) + "}")
        self.assertEqual(paths.steamid64(), SID_A)
        f.write_text('"users"\n{\n' + user.format(sid=SID_A, mr=0) + user.format(sid=SID_B, mr=1) + "}")
        self.assertEqual(paths.steamid64(), SID_B)


class SessionCliTest(unittest.TestCase):
    def run_cli(self, *argv: str) -> str:
        out = io.StringIO()
        with mock.patch("sys.argv", ["coach.practice", *argv]), redirect_stdout(out):
            session_cli.main()
        return out.getvalue()

    def test_install_gsi(self) -> None:
        with mock.patch.object(session_cli.practice, "install_gsi", return_value=Path("/cfg/gsi.cfg")):
            self.assertEqual(self.run_cli("--install-gsi"), "GSI cfg: /cfg/gsi.cfg\n")
        with mock.patch.object(session_cli.practice, "install_gsi", return_value=None):
            self.assertEqual(self.run_cli("--install-gsi"), "CS2 not installed yet\n")

    def test_start_live_abort_print_json(self) -> None:
        with mock.patch.object(session_cli.practice, "start", return_value={"drill": "aim_botz"}) as start, \
                mock.patch.object(session_cli.practice, "live", return_value=None) as live, \
                mock.patch.object(session_cli.practice, "abort", return_value=None) as abort:
            self.assertEqual(json.loads(self.run_cli("--start", "aim_botz")), {"drill": "aim_botz"})
            start.assert_called_once_with("aim_botz", None)
            self.assertIsNone(json.loads(self.run_cli("--live")))
            live.assert_called_once_with()
            abort.assert_not_called()
            self.assertIsNone(json.loads(self.run_cli("--abort")))
            abort.assert_called_once_with(why="")

    def test_refused_exits_3(self) -> None:
        with mock.patch.object(session_cli.practice, "start", side_effect=PracticeError("busy", "match")), \
                self.assertRaises(SystemExit) as cm:
            self.run_cli("--start", "aim_botz")
        self.assertEqual(cm.exception.code, 3)
        out = io.StringIO()
        with mock.patch.object(session_cli.practice, "abort", side_effect=PracticeError("nothing")), \
                mock.patch("sys.argv", ["coach.practice", "--abort"]), redirect_stdout(out), \
                self.assertRaises(SystemExit):
            session_cli.main()
        self.assertEqual(json.loads(out.getvalue()), {"error": "nothing", "detail": None})

    def test_needs_exactly_one_action(self) -> None:
        with mock.patch("sys.stderr", io.StringIO()):
            for argv in ((), ("--live", "--abort")):
                with self.subTest(argv=argv), self.assertRaises(SystemExit) as cm:
                    self.run_cli(*argv)
                self.assertEqual(cm.exception.code, 2)


class VideoTest(unittest.TestCase):
    def test_start_stop_the_unit_without_blocking(self) -> None:
        with mock.patch.object(video.subprocess, "Popen") as popen:
            video.start()
            video.stop()
        quiet = {"stdout": video.subprocess.DEVNULL, "stderr": video.subprocess.DEVNULL}
        self.assertEqual(popen.call_args_list, [
            mock.call(["systemctl", "--user", "start", "--no-block", "cs2-coach-video.service"], **quiet),
            mock.call(["systemctl", "--user", "stop", "--no-block", "cs2-coach-video.service"], **quiet)])


if __name__ == "__main__":
    unittest.main()
