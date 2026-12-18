"""One lineups drill per kind of nade (kuhy, 2026-12-18: "separate drills just for learning smokes,
separate for learning nice flashes and separate for learning all other nades"): coach.nadefresh.KINDS,
nadedrill.session(only=), serverdrills, the review's and frames' "a lineups drill", the demo names,
and coach.today's "from"/"until" days (the swap from 2026-12-19, today's pick left as it was)."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from coach import drilldemo, drillframes, nadedrill, nadefresh, serverdrills, throwreview, today


def lineup(nade: str, i: int) -> dict:
    return {"map": "de_dust2", "nade": nade, "label": f"{nade} {i}", "source": "book", "pos": [0, 0, 0],
            "ang": [0, 0], "land": [1, 1, 1], "radius": 90.0, "how": "throw", "move": "standing", "click": "left",
            "difficulty": "easy", "stage": "aim"}


class Kinds(unittest.TestCase):
    def test_session_takes_only_its_nades(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t)
            ss = [lineup(n, i) for i, n in enumerate(["smokegrenade", "flashbang", "molotov", "hegrenade", "flashbang"])]
            nadedrill.spot_file("de_dust2", folder).write_text(json.dumps(ss))
            nades = {k: [s["nade"] for s in nadedrill.session("de_dust2", folder=folder, every=True, only=only)["spots"]]
                     for k, only in nadefresh.KINDS.items()}
        self.assertEqual(nades, {"nades": ["smokegrenade", "flashbang", "molotov", "hegrenade", "flashbang"],
                                 "smokes": ["smokegrenade"], "flashes": ["flashbang", "flashbang"],
                                 "mollies": ["molotov", "hegrenade"]})

    def test_each_kind_a_server_drill_on_the_lineups_plugin(self) -> None:
        for k in ("smokes", "flashes", "mollies"):
            sd = serverdrills.DRILLS[k]
            self.assertEqual((sd.id, sd.plugin, sd.selftest), (k, "NadeDrill", None))
            with mock.patch.object(nadefresh, "session", return_value={}) as s:
                sd.session("de_mirage", laps=1)
            s.assert_called_once_with("de_mirage", only=nadefresh.KINDS[k], laps=1)
        self.assertTrue({"smokes", "flashes", "mollies", "nades", "util"} <= set(throwreview.GRENADE))
        drills = {d["id"]: d for d in json.loads((Path(__file__).parents[1] / "drills" / "drills.json").read_text())["drills"]}
        self.assertTrue(all(drills[k]["launch"]["server"] for k in ("smokes", "flashes", "mollies")))

    def test_frames_and_demos_of_a_kind_are_the_lineups_drills(self) -> None:
        self.assertEqual(drillframes.plan({"drill": "flashes"}, [])["spread"], True)
        self.assertTrue({"smokes", "nades", "nadedrill"} <= drilldemo._names("smokes"))
        self.assertEqual(drilldemo._names("nope"), {"nope"})


class Days(unittest.TestCase):
    def test_from_and_until_days(self) -> None:
        def d(i: str, **o: object) -> dict:
            return {"id": i, "name": i, "minutes": 10, "daily": False, "target": 10, "higher": True} | o
        plan = {"start_date": "2026-12-15", "pass_streak": 3,
                "drills": [d("nades", until="2026-12-18"), d("util", until="2026-12-18"), d("smokes", **{"from": "2026-12-19"})]}
        picks = [today.pick(plan, [], date(2026, 12, k))[0]["id"] for k in (17, 18, 19, 20)]
        self.assertEqual(picks, ["nades", "util", "smokes", "smokes"])

    def test_the_real_plan_keeps_today(self) -> None:
        """The swap leaves 2026-12-18 (a Lineups day, played) as it was."""
        plan = json.loads((Path(__file__).parents[1] / "drills" / "drills.json").read_text())
        old = plan | {"drills": [x for x in plan["drills"] if not x.get("from")]}
        old = old | {"drills": [{k: v for k, v in x.items() if k != "until"} for x in old["drills"]]}
        day = date(2026, 12, 18)
        self.assertEqual(today.pick(plan, [], day)[0]["id"], today.pick(old, [], day)[0]["id"])
        later = {today.pick(plan, [], date(2026, 12, 19) + timedelta(days=k))[0]["id"] for k in range(14)}
        self.assertTrue({"smokes", "flashes", "mollies"} <= later)
        self.assertFalse({"nades", "util"} & later)


if __name__ == "__main__":
    unittest.main()
