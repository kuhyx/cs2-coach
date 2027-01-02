"""coach.radar: overview parsing, the image folder, the VRF download and the CLI."""
from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from coach import radar

DUST = '"de_dust2"\n{\n "pos_x" "-2476" // corner\n "pos_y" "3239"\n "scale" "4.4"\n}\n'
NUKE = ('"de_nuke"\n{\n "pos_x" "-3453"\n "pos_y" "2887"\n "scale" "7"\n "verticalsections"\n {\n'
        '  "default" { "AltitudeMax" "10000" "AltitudeMin" "-495" }\n'
        '  "lower" // i.e. de_nuke_lower_radar.dds\n  { "AltitudeMax" "-495" "AltitudeMin" "-10000" }\n }\n}\n')


def fake_out(root: Path, maps: dict[str, str], pngs: list[str]) -> None:
    (root / "resource" / "overviews").mkdir(parents=True)
    (root / "panorama" / "images" / "overheadmaps").mkdir(parents=True)
    for name, text in maps.items():
        (root / "resource" / "overviews" / f"{name}.txt").write_text(text)
    for p in pngs:
        (root / "panorama" / "images" / "overheadmaps" / p).write_bytes(b"\x89PNG" + p.encode())


class Parse(unittest.TestCase):
    def test_flat_map(self) -> None:
        self.assertEqual(radar.parse_overview(DUST), {"pos_x": -2476.0, "pos_y": 3239.0, "scale": 4.4})

    def test_two_floors(self) -> None:
        self.assertEqual(radar.parse_overview(NUKE)["lower_below"], -495.0)

    def test_missing_key(self) -> None:
        self.assertIsNone(radar.parse_overview('"x" { "pos_x" "1" "pos_y" "2" }'))


class Folder(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "home"
        p = mock.patch.object(radar, "RADAR", self.tmp / "radar")
        p.start()
        self.addCleanup(p.stop)
        e = mock.patch.dict(os.environ, {"CS2COACH_SERVER_HOME": str(self.home)})
        e.start()
        self.addCleanup(e.stop)

    def test_collect_keeps_maps_with_images(self) -> None:
        out, dest = self.tmp / "out", self.tmp / "dest"
        dest.mkdir()
        fake_out(out, {"de_dust2": DUST, "de_nuke": NUKE, "de_train": NUKE.replace("de_nuke", "de_train"),
                       "Bad-Name": DUST, "noimg": DUST, "broken": "{}"},
                 ["de_dust2_radar_psd.png", "de_nuke_radar_psd.png", "de_nuke_lower_radar_psd.png",
                  "de_train_radar_psd.png", "Bad-Name_radar_psd.png", "broken_radar_psd.png"])
        idx = radar.collect(out, dest)
        self.assertEqual(sorted(idx), ["de_dust2", "de_nuke", "de_train"])
        self.assertIn("lower_below", idx["de_nuke"])
        self.assertNotIn("lower_below", idx["de_train"])  # no lower image: one floor
        self.assertTrue((dest / "de_nuke_lower.png").is_file())
        self.assertFalse((dest / "de_train_lower.png").exists())

    def test_extract_without_vpk(self) -> None:
        self.assertFalse(radar.extract())

    def _vpk(self) -> Path:
        v = radar.vpk()
        v.parent.mkdir(parents=True)
        v.write_bytes(b"vpk")
        return v

    def test_extract_runs_once_until_the_vpk_changes(self) -> None:
        v = self._vpk()
        calls = []

        def dec(src: Path, out: Path) -> None:
            calls.append(src)
            fake_out(out, {"de_dust2": DUST}, ["de_dust2_radar_psd.png"])

        with mock.patch.object(radar, "_decompile", side_effect=dec):
            self.assertTrue(radar.extract())
            self.assertTrue(radar.extract())
            self.assertEqual(len(calls), 1)
            os.utime(v, (9e9, 9e9))
            radar.extract()
            radar.extract(force=True)
        self.assertEqual(len(calls), 3)
        self.assertEqual(radar.overviews()["de_dust2"]["scale"], 4.4)
        self.assertEqual(radar.image("de_dust2"), radar.RADAR / "de_dust2.png")
        self.assertIsNone(radar.image("de_nuke"))
        self.assertIsNone(radar.image("../etc"))

    def test_overviews_bad_file(self) -> None:
        self.assertEqual(radar.overviews(), {})
        radar.RADAR.mkdir()
        (radar.RADAR / radar.INDEX).write_text("[1]")
        self.assertEqual(radar.overviews(), {})

    def test_decompile_calls_vrf(self) -> None:
        with mock.patch.object(radar, "vrf", return_value=Path("/x/cli")), \
                mock.patch.object(radar.subprocess, "run") as run:
            radar._decompile(Path("/v.vpk"), Path("/o"))
        self.assertEqual(run.call_args.args[0][:3], ["/x/cli", "-i", "/v.vpk"])

    def test_vrf_downloads_once(self) -> None:
        d = self.tmp / "vrf"

        def fetch(_url: str, dest: Path) -> None:
            with zipfile.ZipFile(dest, "w") as z:
                z.writestr(zipfile.ZipInfo("Source2Viewer-CLI"), "#!/bin/sh\n")

        fetch("", self.tmp / "same.zip")
        good = hashlib.sha256((self.tmp / "same.zip").read_bytes()).hexdigest()
        with mock.patch.object(radar, "VRF_DIR", d), \
                mock.patch.object(radar.urllib.request, "urlretrieve", side_effect=fetch) as get:
            with self.assertRaisesRegex(OSError, "wrong SHA-256"):
                radar.vrf()
            self.assertEqual(list(d.iterdir()), [])
            get.reset_mock()
            with mock.patch.object(radar, "VRF_SHA256", good):
                exe = radar.vrf()
            self.assertEqual(radar.vrf(), exe)
        self.assertEqual(get.call_count, 1)
        self.assertTrue(os.access(exe, os.X_OK))
        self.assertFalse((d / "cli.zip").exists())

    def test_main(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(radar.main([]), 0)
        self.assertIn("no server VPK", out.getvalue())
        self._vpk()
        with mock.patch.object(radar, "_decompile", side_effect=lambda s, o: fake_out(o, {"de_dust2": DUST},
                                                                                       ["de_dust2_radar_psd.png"])), \
                redirect_stdout(out):
            self.assertEqual(radar.main(["--force"]), 0)
        self.assertIn("1 maps", out.getvalue())
        err = io.StringIO()
        with mock.patch.object(radar, "_decompile", side_effect=subprocess.CalledProcessError(1, "x")), \
                redirect_stderr(err):
            self.assertEqual(radar.main(["--force"]), 1)
        self.assertIn("radar:", err.getvalue())
        with mock.patch.object(radar, "extract", return_value=True), mock.patch.object(radar.sys, "argv", ["x"]), \
                redirect_stdout(out):
            self.assertEqual(radar.main(), 0)
        self.assertEqual(json.loads((radar.RADAR / radar.INDEX).read_text())["de_dust2"]["pos_x"], -2476.0)


if __name__ == "__main__":
    unittest.main()
