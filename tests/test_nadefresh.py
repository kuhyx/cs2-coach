"""coach.nadefresh: a stale lineups spot file is written again before a session; coach.nadetest's
check that the plugin dropped a lineup thrown on the move (review 1797595598)."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import nadedrill as nd
from coach import nadefresh, nadetest
from tests.test_drill_nadedmtimings import GOOD, THROWS, lineup


class FreshTest(unittest.TestCase):
    def test_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out, src = Path(tmp) / "nades", Path(tmp) / "src.json"
            out.mkdir()
            f = nd.spot_file("de_mirage", out)
            self.assertTrue(nadefresh.stale("de_mirage", out, []))   # no file
            f.write_text("{")
            self.assertTrue(nadefresh.stale("de_mirage", out, []))   # unreadable
            ok = nd.book_spot("de_mirage", lineup())
            f.write_text(json.dumps([ok]))
            src.write_text("[]")
            os.utime(f, (100, 100))
            os.utime(src, (200, 200))
            self.assertTrue(nadefresh.stale("de_mirage", out, [src]))   # older than the book or the code
            os.utime(f, (300, 300))
            self.assertFalse(nadefresh.stale("de_mirage", out, [src, Path(tmp) / "gone.json"]))
            for bad in ([{**ok, "move": "W"}], [{**ok, "move": "running_one_step"}], [{**ok, "land": None}], {"x": 1}, [1]):
                f.write_text(json.dumps(bad))
                os.utime(f, (300, 300))
                self.assertTrue(nadefresh.stale("de_mirage", out, [src]), bad)
            f.write_text(json.dumps([ok, {**ok, "move": "crouching"}]))
            self.assertFalse(nadefresh.stale("de_mirage", out, []))
            with mock.patch.object(nd, "OUT", out):
                self.assertFalse(nadefresh.stale("de_mirage"))   # the real sources: older than the file

    def test_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(nd, "BOOK", Path(tmp)):
            (Path(tmp) / "de_mirage-01.json").write_text("[]")
            self.assertEqual(nadefresh.sources(), [Path(tmp) / "de_mirage-01.json", Path(nd.__file__)])

    def test_session_rebuilds_a_stale_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "nades"
            out.mkdir()
            book = Path(tmp) / "book"
            book.mkdir()
            moving = {**lineup(name="Hold W smoke"), "move": "W"}
            (book / "de_dust2-01.json").write_text(json.dumps([moving, *GOOD["de_dust2"]]))
            old = nd.book_spot("de_dust2", moving)   # written before teachable()
            nd.spot_file("de_dust2", out).write_text(json.dumps([old]))
            with mock.patch.object(nd, "BOOK", book), \
                    mock.patch.object(nd.setups, "load_matches", return_value=[{"map": "de_dust2", "throws": THROWS}]), \
                    mock.patch.object(nd.gamelog, "LINEUPS", Path(tmp) / "l.json"), \
                    mock.patch("coach.nadeplan.past_rows", return_value=[]):
                s = nadefresh.session("de_dust2", folder=out)
                labels = [x["label"] for x in json.loads(nd.spot_file("de_dust2", out).read_text())]
                self.assertNotIn(old["label"], labels)
                self.assertTrue(s["spots"] and all(nd.teachable(x) for x in s["spots"]))
                # a staged file (every) stays as staged, moving lineup and all: the plugin drops it
                nd.spot_file("de_dust2", out).write_text(json.dumps([old]))
                with mock.patch.object(nd, "write") as w:
                    self.assertEqual([x["label"] for x in nadefresh.session("de_dust2", folder=out, every=True)["spots"]],
                                     [old["label"]])
                    w.assert_not_called()
                    fresh = nadefresh.session("de_dust2", folder=out)   # stale again: written (mocked), then read
                    w.assert_called_once_with(out=out)
                self.assertEqual([x["label"] for x in fresh["spots"]], [old["label"]])


class MovingCheckTest(unittest.TestCase):
    def test_moving_checks(self) -> None:
        skip = {"event": "skipped", "why": "moving lineup", "n": 1}
        rows = [{"label": "T Xbox smoke (stand still, left click)", "landed": True},
                {"label": "T B Sidewalk Smoke (crouch, jumpthrow)", "landed": False}]   # "walk" inside a word is no move
        ok = lambda reps, rs: nadetest.moving_checks(reps, rs)[0][1]   # noqa: E731
        self.assertTrue(ok([skip, *rows], rows))
        self.assertFalse(ok(rows, rows))   # not dropped
        self.assertFalse(ok([skip, skip, *rows], rows))   # a second row on the hot reload
        self.assertFalse(ok([{**skip, "n": 2}, *rows], rows))
        self.assertFalse(ok([skip], []))
        for label in ("T Xbox smoke" + nadetest.MOVED, "CT Mid (hold W, jumpthrow)", "T Top (walk one step, throw)"):
            moved = {"label": label, "landed": False}
            self.assertFalse(ok([skip, *rows, moved], [*rows, moved]), label)


if __name__ == "__main__":
    unittest.main()
