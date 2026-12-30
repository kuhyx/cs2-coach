"""A spray session's cleared rungs count once: history, tracker and pointer agree however it ends (review 1798651269:
2 clears from 36, tracker and pointer 38, history 40). The evidence is the real one, worked out from the pointer."""
from __future__ import annotations

import json
import time
import unittest
from datetime import date
from unittest import mock

import test_practice  # its fixtures; a module import, so its tests are not collected twice here
import test_rmladder as TL

from coach import gui_data as G
from coach import ledger as L
from coach import practice as P
from coach import rmgun as RG
from coach import rmladder as R


class EndTest(unittest.TestCase):
    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)

    def play(self, ago: int = 600, minutes: int = 1, sprays: int = 20, ak: int = 12, hold: float = 5.8) -> None:
        """A session started `ago` s ago: 2 clean AK sprays of `hold` s, a tap on the board between them, then
        `sprays` - 2 more holds the map's log misses (20 sprays make it countable), all inside two minutes."""
        RG.save(TL.SPRAY, {"log": {"ladder": {"ak47": ak, "m4a1": 12, "m4a1_silencer": 12}}})
        t0 = int(time.time() - ago) // 60 * 60
        with mock.patch.object(TL, "T0", t0):
            lines = TL.result(20, 30, 30) + TL.result(25, 0, 1) + TL.result(45, 30, 30)
            holds = [(19.5 - hold, 19.5), (25.0, 25.05), (44.5 - hold, 44.5)] + [(50 + 3 * i, 51.2 + 3 * i) for i in range(sprays - 2)]
            TL.inputs(P.INPUTS / "spray.csv.gz", holds)
        (self.tmp / "cs2.log").write_text("\n".join(lines))
        self.enterContext(mock.patch.object(R, "log_files", lambda since: [self.tmp / "cs2.log"]))
        P._save_active({"drill": "spray", "started": t0, "date": date.today().isoformat(), "how": "netcon", "map": "recoil_master",
                        "id": 3100869952, "mode": None, "server": None, "minutes": minutes, "stage": "run"})
        P.SAMPLES.write_text("".join(json.dumps({"t": t0 + i, "map": "recoil_master", "me": True, "gun": "weapon_ak47"}) + "\n"
                                     for i in range(0, 121, 10)))

    def ended(self, why: str, score: int = 38) -> dict:
        """The one history line: its why, and its score is the pointer's."""
        self.assertIsNone(P._load_active())
        [row] = P.history.load()
        self.assertEqual((row["why"], row["evidence"]["score"], sum(RG.load(TL.SPRAY).values())), (why, score, score))
        return row

    def test_logged_by_itself_at_its_full_minutes(self) -> None:
        self.play()
        P._tick()
        row = self.ended("logged")
        [s] = G.load_tracker()["sessions"]
        self.assertEqual((s["value"], s["evidence"]["log"]["from"], RG.load(TL.SPRAY)["ak47"]), (38, 36, 14))
        self.assertEqual(row["evidence"]["active_min"], s["evidence"]["active_min"])

    def test_clears_into_the_next_bullet_time_keep_their_minutes(self) -> None:
        """AK 10 -> 12 is 25% -> 50%: worked out again from 12, the same sprays were off the ladder, so 0 minutes."""
        self.play(ak=10, hold=11.6)
        self.assertEqual(P.finish()["logged"], 36)
        row = self.ended("logged", 36)
        self.assertEqual((row["evidence"]["active_min"], row["evidence"]["off_ladder_min"]), (2, {}))
        self.assertEqual(L.done(date.today().isoformat()), {"spray"})

    def test_partial_dropped_and_stale(self) -> None:
        for why, end, ago in (("partial", P.finish, 600), ("dropped", P.abort, 600), ("stale", P._tick, P.MAX_SESSION + 600)):
            with self.subTest(why):
                P.history.HISTORY.unlink(missing_ok=True)
                self.play(ago, minutes=30)
                end()
                self.assertEqual(self.ended(why)["evidence"]["active_min"], 2)
                self.assertEqual(G.load_tracker()["sessions"], [])

    def test_dropped_after_two_sprays_only(self) -> None:
        self.play(sprays=2)
        P.abort()
        self.assertFalse(self.ended("dropped")["evidence"]["countable"])  # too few for the lock, its clears are still his

    def test_an_error_after_the_end_never_ends_it_twice(self) -> None:
        for fails in (mock.patch.object(P.sessionreview, "queue", side_effect=OSError("disk full")),
                      mock.patch.object(P.recording, "stop", side_effect=OSError("no systemctl"))):
            with self.subTest(fails.attribute):
                P.history.HISTORY.unlink(missing_ok=True)
                G.save_tracker({"sessions": []})
                self.play()
                with fails, self.assertRaises(OSError):
                    P._tick()
                P._tick()  # the next upkeep round, or a restarted coach's first
                self.ended("logged")
                self.assertEqual([s["value"] for s in G.load_tracker()["sessions"]], [38])
