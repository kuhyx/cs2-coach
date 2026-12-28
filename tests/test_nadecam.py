import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from coach import nadecam, nadefresh, serverdrills

REPO = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("nadecam_tool", REPO / "tools" / "peekserver" / "nadecam.py")
tool = importlib.util.module_from_spec(_SPEC)
# Run as a script, the repo root is not on sys.path: the tool puts it there itself.
with mock.patch.object(sys, "path", [p for p in sys.path if Path(p or ".").resolve() != REPO]):
    _SPEC.loader.exec_module(tool)


def probe(p: dict, **kw) -> dict:
    return {"event": "cam_probe", "label": p["label"], "eye": [p["at"][0], p["at"][1], p["at"][2] + 30],
            "cam_clear": True, "cam_u": 200, "cam_line": None} | kw


def thrown(**kw) -> dict:
    return {"landed": True, "label": "A", "cam_clear": True, "cam_u": 316, "cam_line": 60, "cam_slip": 0.2} | kw


OPEN = [nadecam.BOXED[0]]


class TestNadeCam(unittest.TestCase):
    def test_stage_is_the_boxes_and_the_books_bursts(self) -> None:
        book = {"de_x": [{"pos": [0, 0, 0], "land": [0, 10, 5]}, {"pos": [1, 1, 0], "land": [1, 1, 9]}]}
        with mock.patch("coach.nadedrill.load_book", return_value=book):
            self.assertEqual(nadecam.stage("de_x")[len(nadecam.BOXED):], [{"label": f"book {len(nadecam.BOXED)}", "at": [0, 10, 5], "dir": [0.0, 1.0]}])
            self.assertEqual(nadecam.stage("de_y"), nadecam.BOXED)

    def test_sees(self) -> None:
        self.assertTrue(nadecam.sees([-200, 100, 50], [0, 0, 0], [nadecam.WALL_R]))
        self.assertFalse(nadecam.sees([-200, -100, 50], [0, 0, 0], [nadecam.WALL_R]))

    def test_checks(self) -> None:
        def ok(*rows, staged=OPEN) -> list[bool]:
            return [b for _, b in nadecam.checks(list(rows), staged)]
        good = probe(OPEN[0])
        self.assertEqual(ok(good, thrown()), [True, True, True])
        self.assertEqual(ok(), [False, False, False])
        self.assertEqual(ok(good, thrown(cam_clear=False)), [True, False, True])
        self.assertEqual(ok(good, thrown(cam_line=3)), [True, False, True])
        self.assertEqual(ok(good, thrown(cam_slip=117)), [True, True, False])
        for bad in ({"cam_clear": False}, {"cam_line": 2}, {"cam_u": 90}):
            self.assertEqual(ok(probe(OPEN[0], **bad), thrown()), [False, True, True])
        short = nadecam.BOXED[-1]
        self.assertTrue(ok(probe(short, cam_u=60), thrown(), staged=[short])[0])   # some eye sees it, however near
        self.assertFalse(ok(probe(short, eye=[0, 0, 200]), thrown(), staged=[short])[0])   # over the roof
        with mock.patch.object(nadecam, "stage", return_value=OPEN):
            self.assertTrue(nadecam.checks([good, thrown()])[0][1])

    def test_evidence(self) -> None:
        rows = [thrown(), thrown(label="B", cam_clear=False), thrown(cam_clear=None), {"event": "x", "cam_clear": False}]
        self.assertEqual(nadecam.evidence(rows), {"landing_views": 2, "landing_views_blocked": 1, "blocked_at": ["B"]})

    def test_the_session_carries_the_landings(self) -> None:
        with mock.patch.object(nadefresh.nadedrill, "session", return_value={"spots": []}):
            self.assertEqual(nadefresh.session("de_x", folder=Path("x"), every=True, cam_probe=OPEN)["cam_probe"], OPEN)

    def test_the_tool_plays_inferno_with_the_reviews_landings(self) -> None:
        def e2e_main(argv):
            t = serverdrills.DRILLS["nades"].selftest
            with tempfile.TemporaryDirectory() as tmp:
                opts = t.stage(Path(tmp), 2)
                spots = json.loads(next(Path(tmp, "nades").iterdir()).read_text())
            self.assertEqual((argv, t.map, len(spots)), (["--drill", "nades"], "de_inferno", len(tool.LABELS)))
            self.assertEqual(opts["cam_probe"][:3], nadecam.REAL)
            self.assertFalse(t.checks([probe(nadecam.REAL[0]), probe(OPEN[0])])[0][1])   # the others got none
            return 0
        with mock.patch.object(tool.e2e, "main", e2e_main), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(tool.main(), 0)
        self.assertEqual(out.getvalue().count("cam_probe"), 1)
