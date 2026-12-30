"""coach.nadetest.test_stage: the self flash copies (coach.nadeselfflash) staged last."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import nadedrill as nd
from coach import nadeselfflash, nadetest
from tests.test_drill_nadedmtimings import THROWS, lineup


class StageFlash(unittest.TestCase):
    def test_stage_flash(self) -> None:
        flash = {**lineup(name="Car Bottom Flash"), "label": "F (self flash) (learn)", "stage": "learn"}
        face = {**flash, "label": "F (face flash) (learn)"}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(nd, "spot_file", side_effect=lambda mp, folder=Path(tmp) / "none": folder / f"n_{mp}.json"), \
                mock.patch.object(nd.setups, "load_matches", return_value=[{"map": "de_dust2", "throws": THROWS}]), \
                mock.patch.object(nd.gamelog, "LINEUPS", Path(tmp) / "l.json"), mock.patch.object(nd, "BOOK", Path(tmp)), \
                mock.patch.object(nadeselfflash, "stage", return_value=[flash, face]) as stage:
            opts = nadetest.test_stage(Path(tmp), 4)
            ss = json.loads((opts["folder"] / "n_de_dust2.json").read_text())
            rows = [json.loads(x) for x in Path(opts["taught"]).read_text().splitlines()[:-2]]
            del ss[-1]   # nadelift's
        self.assertTrue(stage.call_args.args[0])   # the map's spots
        self.assertEqual([ss[-8]["label"], ss[-5]["label"]], [flash["label"], face["label"]])   # after the bounce copy; nadetest.naderefind's two between, then coach.nadestill's
        first = {k: v for k, v in ss[0].items() if k not in ("recall", "recall_n")}
        self.assertEqual(ss[-3:-1], nadetest.nadewrongaim.stage([first]))   # WrongAim.cs; nadebad's last
        self.assertLessEqual({flash["label"], face["label"]}, {r["label"] for r in rows if r["landed"]})


if __name__ == "__main__":
    unittest.main()
