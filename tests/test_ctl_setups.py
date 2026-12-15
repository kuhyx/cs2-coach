"""coach.setups: reading match reports, deploying cfgs and the CLI (all in temp dirs)."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import setups

DUEL = {"round": 3, "weapon": "awp",
        "me": {"x": 1.0, "y": 2.0, "z": 3.0, "yaw": 0.0, "pitch": 0.0, "place": None},
        "enemy": {"x": 4.0, "y": 5.0, "z": 6.0, "yaw": 0.0, "pitch": 0.0}}


class LoadMatchesTest(unittest.TestCase):
    def test_oldest_first_broken_reports_skipped(self) -> None:
        d = Path(tempfile.mkdtemp())
        for i, (name, body) in enumerate((("b.json", {"map": "old"}), ("a.json", {"map": "new"}),
                                          ("c.json", "{broken"))):
            f = d / name
            f.write_text(body if isinstance(body, str) else json.dumps(body))
            os.utime(f, (1000 + i, 1000 + i))
        (d / "notes.txt").write_text("not a report")
        self.assertEqual(setups.load_matches(d), [{"map": "old"}, {"map": "new"}])

    def test_write_reads_the_reports_when_none_given(self) -> None:
        out = Path(tempfile.mkdtemp())
        with mock.patch.object(setups, "load_matches", lambda: [{"map": "de_nuke", "lost_duels": [DUEL]}]):
            (f,) = setups.write(None, out)
        self.assertEqual(f, out / "cs2coach_peeks_de_nuke.cfg")
        self.assertIn("? vs ? (1x, awp)", f.read_text())  # no callouts: shown as '?'


class DeployTest(unittest.TestCase):
    def test_copies_into_the_cs2_cfg_folder(self) -> None:
        src, cs2 = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (cs2 / "game" / "csgo" / "cfg").mkdir(parents=True)
        f = src / "cs2coach_peeks_de_nuke.cfg"
        f.write_text("sv_cheats 1\n")
        with mock.patch.object(setups, "cs2_dir", lambda: cs2):
            dest = setups.deploy([f])
        self.assertEqual(dest, cs2 / "game" / "csgo" / "cfg")
        self.assertEqual((dest / f.name).read_text(), "sv_cheats 1\n")

    def test_no_cs2(self) -> None:
        with mock.patch.object(setups, "cs2_dir", lambda: None):
            self.assertIsNone(setups.deploy([Path("x.cfg")]))


class MainTest(unittest.TestCase):
    def run_main(self, argv: list[str]) -> tuple[list, mock.Mock]:
        files = [Path("/tmp/a.cfg"), Path("/tmp/b.cfg")]
        with mock.patch.object(setups, "write", return_value=files), \
                mock.patch.object(setups, "deploy", return_value=Path("/cs2/cfg")) as deploy, \
                mock.patch("sys.argv", ["setups", *argv]), mock.patch("builtins.print") as out:
            setups.main()
        return [c.args for c in out.call_args_list], deploy

    def test_writes_and_lists(self) -> None:
        printed, deploy = self.run_main([])
        self.assertEqual(printed, [(Path("/tmp/a.cfg"),), (Path("/tmp/b.cfg"),)])
        deploy.assert_not_called()

    def test_deploy(self) -> None:
        printed, deploy = self.run_main(["--deploy"])
        deploy.assert_called_once_with([Path("/tmp/a.cfg"), Path("/tmp/b.cfg")])
        self.assertEqual(printed[-1], ("deployed to", Path("/cs2/cfg")))


if __name__ == "__main__":
    unittest.main()
