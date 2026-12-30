"""tools/lineups_import.py: cs2util's curated lineups into drills/lineups/."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("lineups_import", REPO / "tools" / "lineups_import.py")
LI = importlib.util.module_from_spec(_SPEC)
sys.modules["lineups_import"] = LI
with mock.patch.object(sys, "path", [p for p in sys.path if Path(p or ".").resolve() != REPO]):
    _SPEC.loader.exec_module(LI)  # type: ignore[union-attr]

from coach import nadedrill  # noqa: E402
from tools.peekserver import nadecal as CAL  # noqa: E402


def pos(pid: str, team: str = "t", jump: bool = True, move: str = "W", click: str = "left", eff=True, typ="smoke") -> dict:
    return {"positionId": pid, "mapId": "mirage", "type": typ, "team": team, "isHidden": False,
            "translations": {"en": {"name": "Window Smoke "}}, "needJump": jump, "movement": move,
            "mouseButton": click, "difficulty": "hard",
            "pos": "setpos 1296.000000 -352.000000 -103.968750;setang -41.969975 -172.165314 0.000000",
            "worldCoordinates": {"effectPosition": {"x": -1193.92, "y": -713.5, "z": -165.97}} if eff else "$undefined"}


def page(ps: list[dict]) -> str:
    """A list page as the site sends it: React data in self.__next_f.push strings, cut anywhere."""
    data = '["$","$L28",null,{"positions":' + json.dumps(ps) + ',"x":1}]'
    half = len(data) // 2
    return "".join(f"<script>self.__next_f.push([1,{json.dumps(c)}])</script>" for c in (data[:half], data[half:]))


class ImportTest(unittest.TestCase):
    def test_positions_and_entry(self) -> None:
        ps = LI.positions(page([pos("a"), pos("b", eff=False), pos("c", team="ct", jump=False, move="standing", click="right")]))
        self.assertEqual([p["positionId"] for p in ps], ["a", "b", "c"])
        a = LI.entry("de_mirage", ps[0])
        self.assertEqual(a, {"id": "mirage-smoke-a", "side": "T", "nade": "smokegrenade", "name": "Window Smoke",
                             "target": "a", "callout": "Window", "instruction": "",
                             "how": "jumpthrow", "move": "W", "click": "left", "difficulty": "hard",
                             "pos": [1296.0, -352.0, -167.97], "ang": [-41.97, -172.17], "land": [-1193.9, -713.5, -166.0],
                             "src": "https://www.cs2util.com/mirage/smoke/a"})
        self.assertIsNone(LI.entry("de_mirage", ps[1]))  # no recorded burst
        # cs2util says jumpthrow, his landings say standing (LI.STANDING)
        self.assertEqual(LI.entry("de_mirage", pos("ct-spawn-smoke-from-tetris"))["how"], "throw")
        c = LI.entry("de_mirage", ps[2])
        self.assertEqual(LI.entry("de_mirage", {**ps[0], "movement": "crouching"})["pos"][2], -149.97)  # a crouched eye: 46 up
        self.assertEqual((c["side"], c["how"], c["click"]), ("CT", "throw", "right"))
        self.assertEqual(LI.positions("<html></html>"), [])
        self.assertIsNone(LI.entry("de_mirage", {**ps[0], "team": "spectator"}))  # no side
        fash = LI.entry("de_mirage", {**ps[0], "translations": {"en": {"name": "Ramp Fash From T Ramp"}}, "areas": ["Smipers Nest"]})
        self.assertEqual((fash["name"], fash["callout"]), ("Ramp Flash From T Ramp", "Ramp"))   # cs2util's typo fixed (coach.nadetypos)
        self.assertEqual(LI.entry("de_mirage", {**ps[0], "translations": {"en": {"name": "Moloto From Ramp"}}, "areas": ["Smipers Nest"]})["callout"],
                         "Snipers Nest")   # an area's too

    def test_callout(self) -> None:
        """What a teammate calls: the target of "X Smoke From Y", the kind and "fast" or "one-way" dropped."""
        self.assertEqual(LI.callout("Window Smoke From T Spawn"), "Window")
        self.assertEqual(LI.callout("fast one-way jungle smoke from palace"), "Jungle")
        self.assertEqual(LI.callout("B Short Smoke 2"), "B Short")
        self.assertEqual(LI.callout("Pop Flash"), "Pop Flash")   # nothing left: the name
        self.assertEqual(LI.callout("Molotov from Ramp", ["firebox"]), "Firebox")   # nothing left: its area
        self.assertEqual(LI.callout("Molotov from Ramp", [3]), "Molotov from Ramp")

    def test_fetch(self) -> None:
        resp = mock.MagicMock()
        resp.__enter__.return_value.read.return_value = "<html>é</html>".encode()
        with mock.patch.object(LI.urllib.request, "urlopen", return_value=resp) as op:
            self.assertEqual(LI.fetch("https://www.cs2util.com/mirage/smoke"), "<html>é</html>")
        req = op.call_args.args[0]
        self.assertEqual((req.full_url, op.call_args.kwargs), ("https://www.cs2util.com/mirage/smoke", {"timeout": 30}))
        self.assertIn("cs2-coach", req.get_header("User-agent"))

    def test_load_map_and_main(self) -> None:
        top = {**pos("b"), "hotspotId": "win", "translations": {"en": {"name": "Window Top Smoke From CT",
                                                                      "instruction": " Hold W, jumpthrow "}}}
        pages = {"smoke": [{**pos("a"), "hotspotId": "win"}, pos("a2"), top], "molotov": [pos("m", typ="molotov")],
                 "flash": [], "grenade": []}
        got = LI.load_map("de_mirage", get=lambda url: page(pages[url.rsplit("/", 1)[1]]), wait=lambda s: None)
        self.assertEqual([(e["nade"], e["name"]) for e in got],
                         [("smokegrenade", "Window Smoke"), ("smokegrenade", "Window Smoke (2)"),
                          ("smokegrenade", "Window Top Smoke From CT"),
                          ("molotov", "Window Smoke (3)")])  # one name a side: the drill's rows go by label
        self.assertEqual([(e["target"], e["callout"], e["instruction"]) for e in got[:3]],
                         [("win", "Window", ""), ("a2", "Window", ""), ("win", "Window", "Hold W, jumpthrow")])
        # one call a target: its lineups' shortest ("Window", not "Window Top")
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "lineups"
            CAL.save({"de_dust2": [{"id": "old"}], "de_mirage": [{"id": "x" * 9000}] * 3}, f)
            orig, orig_sleep = LI.load_map, LI.time.sleep
            LI.load_map = lambda mp: got if mp == "de_mirage" else []
            LI.time.sleep = lambda s: None
            try:
                LI.main(["de_mirage", "de_nuke"], f)
            finally:
                LI.load_map, LI.time.sleep = orig, orig_sleep
            book = nadedrill.load_book(f)
            self.assertEqual(list(book), ["de_dust2", "de_mirage"])  # nuke read nothing: not added
            self.assertEqual(len(book["de_mirage"]), 4)   # its 3 old files replaced by one
            self.assertEqual(sorted(x.name for x in f.iterdir()), ["README.md", "de_dust2-01.json", "de_mirage-01.json"])
            self.assertEqual((f / "README.md").read_text(), LI.ABOUT + "\n")


if __name__ == "__main__":
    unittest.main()
