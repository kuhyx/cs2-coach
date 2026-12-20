"""coach.peektest: the spots a bot playing me can win, the staged session, the plugin's clock."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import peekreplay, peektest, serverdrills


def spot(weapon: str, health: int | None, label: str = "") -> dict:
    return {"label": label, "me": {"weapon": weapon}, "killer": {"health": health}}


class PickTest(unittest.TestCase):
    def test_pick_rifles_first_then_the_nearest_duels(self) -> None:
        def at(weapon: str, metres: float, label: str) -> dict:
            return {**spot(weapon, 10, label), "me_frames": [[0, 0, 0, 0]], "frames": [[0, metres, 0, 0]]}
        ss = [at("weapon_glock", 100, "pistol"), at("weapon_ak47", 600, "near"), at("weapon_m4a1", 300, "close"),
              at("weapon_awp", 1500, "far"), at("weapon_ak47", 1500, "farther rifle")]
        self.assertEqual([s["label"] for s in peektest.pick(ss, 5)], ["close", "near", "far", "farther rifle", "pistol"])
        self.assertEqual(peektest.gap(spot("weapon_ak47", 1)), 0)  # no paths

    def test_stage_puts_the_winnable_spots_in_the_temp_dir_and_the_laps_short(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            (src / f"replay_{peektest.TEST_MAP}.json").write_text(json.dumps([spot("weapon_glock", 10), spot("weapon_ak47", 90)]))
            with mock.patch.object(peekreplay, "replay_file", lambda mp, folder=src: folder / f"replay_{mp}.json"):
                opts = peektest.stage(Path(tmp), 1)
            self.assertEqual(opts, {"folder": Path(tmp) / "peeks", "wins_needed": 1,
                                    "lap_wins": peektest.TEST_LAP_WINS, "plugin_minutes": peektest.PLUGIN_MINUTES,
                                    "past": opts["past"]})  # coach.peekback
            staged = json.loads((Path(tmp) / "peeks" / f"replay_{peektest.TEST_MAP}.json").read_text())
        self.assertEqual([s["me"]["weapon"] for s in staged], ["weapon_ak47"])

    def test_the_plugin_ends_it_on_its_clock_in_game_time_fast(self) -> None:
        st = serverdrills.DRILLS["peeks"].selftest
        self.assertEqual((st.end, st.minutes, st.timescale), ("timeup", peektest.MINUTES, peektest.TIMESCALE))


if __name__ == "__main__":
    unittest.main()
