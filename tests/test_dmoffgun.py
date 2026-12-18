"""coach.dmoffgun: "Not your gun: buy AK/M4A1-S" as soon as an off-list primary is in his hands
over 3 s (review 1797522606: he spawned with a Galil), cleared as the gun changes."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import dmdrill, dmhint, dmoffgun, dmvideo, dmwarn, session_math

A = {"drill": "dm", "mode": "deathmatch", "started": 0.0}
GUNS = ["weapon_ak47", "weapon_m4a1_silencer", "weapon_usp_silencer"]


def s(t: float, gun: str | None = "weapon_galilar", me: bool = True, hp: int | None = 100,
      phase: str = "live", mode: str = "deathmatch") -> dict:
    return {"t": t, "mode": mode, "phase": phase, "me": me, "hp": hp, "gun": gun, "kills": 0, "rhs": 0}


class InHandTest(unittest.TestCase):
    def test_the_run_of_the_gun_in_his_hands(self) -> None:
        self.assertIsNone(dmoffgun.in_hand(A, []))
        self.assertEqual(dmoffgun.in_hand(A, [s(1.0), s(2.0), s(3.0, None), s(4.0)]), {"gun": "weapon_galilar", "since": 1.0})
        self.assertEqual(dmoffgun.in_hand(A, [s(1.0), s(2.0, "weapon_ak47"), s(3.0, "weapon_galilar")]),
                         {"gun": "weapon_galilar", "since": 3.0})  # changed and back: a new run
        self.assertEqual(dmoffgun.in_hand(A, [s(1.0, hp=None)]), {"gun": "weapon_galilar", "since": 1.0})  # older posts: no health

    def test_none_dead_watching_or_off_the_live_map(self) -> None:
        self.assertIsNone(dmoffgun.in_hand(A, [s(1.0), s(2.0, hp=0)]))
        self.assertIsNone(dmoffgun.in_hand(A, [s(1.0), s(2.0, me=False)]))
        self.assertIsNone(dmoffgun.in_hand(A, [s(1.0), s(2.0, phase="warmup")]))
        self.assertIsNone(dmoffgun.in_hand(A, [s(1.0), s(2.0, mode="competitive")]))
        self.assertIsNone(dmoffgun.in_hand(A, [s(1.0, None)]))
        self.assertEqual(dmoffgun.in_hand(A, [s(1.0), s(2.0, hp=0), s(5.0)]), {"gun": "weapon_galilar", "since": 5.0})  # respawned


class WarnTest(unittest.TestCase):
    def rules(self, held: str, since: float = 0.0, **kw: object) -> dict:
        return {"guns": GUNS, "in_hand": {"gun": held, "since": since}} | kw

    def test_after_three_seconds_of_an_off_list_primary(self) -> None:
        r = self.rules("weapon_galilar")
        self.assertIsNone(dmoffgun.warn(r, dmoffgun.HOLD_S))
        self.assertEqual(dmoffgun.warn(r, 3.5), "Not your gun: buy AK/M4A1-S")
        self.assertEqual(dmoffgun.warn(self.rules("weapon_awp"), 9.0), "Not your gun: buy AK/M4A1-S")

    def test_his_guns_pistols_knives_and_grenades_say_nothing(self) -> None:
        for gun in ("weapon_ak47", "weapon_usp_silencer", "weapon_deagle", "weapon_knife_t", "weapon_bayonet", "weapon_flashbang", "weapon_c4"):
            self.assertIsNone(dmoffgun.warn(self.rules(gun), 9.0), gun)
        self.assertIsNone(dmoffgun.warn({"guns": GUNS}, 9.0))
        self.assertIsNone(dmoffgun.warn({"in_hand": {"gun": "weapon_galilar", "since": 0.0}}, 9.0))  # no guns known

    def test_past_the_first_rifle_kill_only_that_rifle(self) -> None:
        r = self.rules("weapon_m4a1_silencer", gun="weapon_ak47")
        self.assertEqual(dmoffgun.warn(r, 9.0), "Not your gun: buy AK")
        self.assertIsNone(dmoffgun.warn(self.rules("weapon_usp_silencer", gun="weapon_ak47"), 9.0))
        self.assertEqual(dmoffgun.warn({"guns": ["weapon_famas", "weapon_m4a1"], "in_hand": {"gun": "weapon_aug", "since": 0.0}}, 9.0),
                         "Not your gun: buy famas/M4A4")
        self.assertEqual(dmoffgun.warn({"guns": ["weapon_glock"], "in_hand": {"gun": "weapon_aug", "since": 0.0}}, 9.0),
                         "Not your gun: buy glock")  # no rifle of his: his guns


class LiveTest(unittest.TestCase):
    def test_first_on_the_strip_and_gone_once_scored(self) -> None:
        a = {"drill": "dm", "started": 0.0}
        rules = {"guns": GUNS, "in_hand": {"gun": "weapon_galilar", "since": 0.0}, "lost": {"weapon_galilar": 1}}
        with mock.patch.object(dmvideo, "look", return_value=None), mock.patch.object(dmwarn, "held", return_value=None):
            self.assertEqual(dmhint.hint(a, {"seen_map": True, "rules": rules}, now=10.0),
                             "Not your gun: buy AK/M4A1-S · Not your gun (galilar): 1 kills not counted")
            self.assertIsNone(dmhint.hint(a, {"seen_map": True, "rules": rules | {"in_hand": None, "lost": {}}}, now=10.0))
        self.assertEqual(dmhint.hint(a | {"stage": "score"}, {"seen_map": True, "rules": rules}, now=10.0),
                         "Not your gun (galilar): 1 kills not counted")

    def test_judge_keeps_the_gun_in_his_hands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            dmdrill.dm_file(folder).write_text('{"guns": ["weapon_ak47"], "rule": "tap"}')
            ev = dmdrill.judge(A, [s(10.0), s(12.0)], [], [], [(10.0, 12.0)], 2.0, folder, folder)
            self.assertEqual(ev["rules"]["in_hand"], {"gun": "weapon_galilar", "since": 10.0})
            self.assertNotIn("in_hand", dmdrill.judge(A, [], [], [], [], 0.0, folder, folder)["rules"])

    def test_gsi_health(self) -> None:
        self.assertEqual(session_math.gsi_sample({"player": {"state": {"health": 0}}})["hp"], 0)
        self.assertIsNone(session_math.gsi_sample({})["hp"])
