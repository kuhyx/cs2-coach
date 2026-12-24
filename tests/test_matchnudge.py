"""coach.matchnudge (review 1798138088, idea 2): idle in a live match, he is told once per idle stretch, and its
seconds are kept as idle_s. Only his own live, alive time counts, and only while the key recorder is known to run."""
from __future__ import annotations

import gzip
import json
import time
import unittest
from unittest import mock

import pytest
import test_practice  # its fixtures; a module import, so its tests are not collected twice here

from coach import dmblock, dmwarn, history, matchnudge, peekserver, practice

T = 1000.0
A = {"drill": "match", "started": T, "stage": "run", "modes": ["premier"]}
ON = {"gsi": True, "on_map": True, "recorder": "silent"}
TOLD = ("You're idle in a live match", "No key, click or mouse move for 60 s")


def post(t: float, **kw: object) -> dict:
    return {"t": T + t, "mode": "premier", "phase": "live", "round": "live", "me": True, "hp": 100} | kw


def posts(lo: int, hi: int, **kw: object) -> list[dict]:
    return [post(t, **kw) for t in range(lo, hi, 10)]


def idle(samples: list[dict], now: float, events: tuple[float, ...] = (), a: dict = A, ev: dict = ON) -> dict:
    """evidence() `now` s into the match, with input at `events`."""
    quiet: list = []
    seen = list(matchnudge.watch(a, ((T + t, "m", "") for t in events), T + now, quiet))
    assert [t - T for t, _, _ in seen] == list(events)  # every event passed on
    return matchnudge.evidence(a, ev, samples, quiet, T + now)


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch) -> dict:
    w: dict = {"told": [], "saved": []}
    monkeypatch.setattr(dmblock, "_send", lambda head, body: w["told"].append((head, body)))
    monkeypatch.setattr(dmwarn, "_play", lambda sound: w["told"].append(sound))
    monkeypatch.setattr(practice, "_save_active", lambda a: w["saved"].append(json.loads(json.dumps(a))))
    return w


def test_a_minute_without_input_is_an_idle_stretch() -> None:
    assert idle(posts(0, 60), 59) == {"idle_s": 0, "idle_since": None}
    assert idle(posts(0, 70), 60) == {"idle_s": 60, "idle_since": T}
    assert idle(posts(0, 100), 95, (20, 30)) == {"idle_s": 65, "idle_since": T + 30}  # from his last input
    assert idle(posts(0, 100), 95, (5, 50)) == {"idle_s": 0, "idle_since": None}


def test_an_input_ends_it_and_the_row_adds_them_up() -> None:
    assert idle(posts(0, 100), 95, (80, 81)) == {"idle_s": 80, "idle_since": None}
    assert idle(posts(0, 200), 195, (80, 81)) == {"idle_s": 80 + 114, "idle_since": T + 81}


@pytest.mark.parametrize("off", [{"me": False}, {"hp": 0}, {"hp": None}, {"phase": "warmup"}, {"phase": "intermission"},
                                 {"phase": "gameover"}, {"round": "freezetime"}, {"round": "over"}, {"mode": "casual"}])
def test_time_he_cannot_play_is_not_idle_but_does_not_end_the_stretch(off: dict) -> None:
    assert idle(posts(0, 300, **off), 295) == {"idle_s": 0, "idle_since": None}
    rest = posts(0, 40) + posts(40, 200, **off)
    assert idle(rest, 195) == {"idle_s": 0, "idle_since": None}  # 40 s, then e.g. dead for 155 s
    assert idle(rest + posts(200, 230), 215)["idle_since"] is None  # alive again: 55 s in all
    assert idle(rest + posts(200, 230), 220) == {"idle_s": 60, "idle_since": T}


def test_dead_or_gone_he_is_not_told_yet() -> None:
    s = posts(0, 90) + posts(90, 120, me=False)
    assert idle(s, 115) == {"idle_s": 90, "idle_since": None}  # idle, but dead now
    assert idle(posts(0, 90), 95, ev=ON | {"gsi": False})["idle_since"] is None  # CS2 went quiet
    assert idle([], 95) == {"idle_s": 0, "idle_since": None}


def test_without_a_round_phase_the_map_phase_decides() -> None:
    assert idle(posts(0, 70, round=None), 65) == {"idle_s": 65, "idle_since": T}


def test_no_proof_without_the_recorder() -> None:
    for ev in (ON | {"recorder": "down"}, ON | {"recorder": None}, {"gsi": True, "inputs": False}, {"gsi": True}):
        assert idle(posts(0, 100), 95, ev=ev) == {}
    assert idle(posts(0, 100), 95, ev={"gsi": True, "inputs": True})["idle_s"] == 95  # a key log, no "recorder" yet
    assert idle(posts(0, 100), 95, ev=ON | {"recorder": "ok", "inputs": False})["idle_s"] == 95


def test_other_drills_are_left_alone() -> None:
    dm, events = A | {"drill": "dm"}, iter([])
    quiet: list = []
    assert matchnudge.watch(dm, events, T + 95, quiet) is events
    assert matchnudge.evidence(dm, ON, posts(0, 100), [(T, T + 95)], T + 95) == {}


@pytest.mark.parametrize("auto", [True, False])
def test_told_once_a_stretch(world: dict, auto: bool) -> None:
    a = A | {"auto": auto}
    matchnudge.check(a, ON | {"idle_since": None})
    assert world["told"] == []
    for _ in range(3):
        matchnudge.check(a, ON | {"idle_since": T})
    assert world["told"] == [TOLD, matchnudge.SOUND] and [s["idle_told"] for s in world["saved"]] == [T]
    matchnudge.check(world["saved"][-1], ON | {"idle_since": T})  # a coach restart: the session on disk knows
    assert len(world["told"]) == 2
    matchnudge.check(a, ON | {"idle_since": T + 300})  # he played, then went idle again
    assert world["told"] == [TOLD, matchnudge.SOUND] * 2


def test_a_sample_keeps_the_rounds_phase() -> None:
    assert matchnudge.sample({"round": {"phase": "freezetime"}}) == {"round": "freezetime"}
    assert matchnudge.sample({}) == {"round": None}


class TickTest(unittest.TestCase):
    """Through coach.practice: GSI posts and a key log in, one notification and the history row out."""

    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)
        self.told: list = []
        for p in (mock.patch.object(peekserver, "stop", lambda force=False: None),
                  mock.patch.object(dmblock, "_send", lambda head, body: self.told.append(head)),
                  mock.patch.object(dmwarn, "_play", self.told.append)):
            p.start()
            self.addCleanup(p.stop)

    def played(self, auto: bool, posts_: int = 13) -> None:
        """A match he started 2 min ago and last touched 100 s ago, alive in a live round since."""
        practice.start("match")
        a = practice._load_active() | {"started": time.time() - 120} | ({"auto": True, "map": "de_dust2"} if auto else {})
        practice._save_active(a)
        with gzip.open(practice.INPUTS / "m.csv.gz", "wt") as f:
            f.write(f"# anchor unix={a['started']:.3f} xtime=0\n5000,k+,w,,\n20000,k-,w,,\n")
        for _ in range(posts_):
            practice.on_gsi({"provider": {"steamid": "1"}, "map": {"name": "de_dust2", "mode": "premier", "phase": "live"},
                             "round": {"phase": "live"}, "player": {"steamid": "1", "state": {"health": 100}}})
        rows = [json.loads(x) for x in practice.SAMPLES.read_text().splitlines()]
        practice.SAMPLES.write_text("".join(json.dumps(s | {"t": a["started"] + i * 10}) + "\n" for i, s in enumerate(rows)))

    def test_an_idle_match_tells_him_once_and_keeps_idle_s(self) -> None:
        for auto in (True, False):
            with self.subTest(auto=auto):
                self.told.clear()
                self.played(auto)
                for _ in range(3):
                    self.assertIsNone(practice._tick())
                self.assertEqual(self.told, [TOLD[0], matchnudge.SOUND])
                self.assertIsNotNone(practice._load_active())  # the match goes on
                practice._save_active(None)
                self.assertAlmostEqual(history.load()[-1]["evidence"]["idle_s"], 100, delta=2)

    def test_not_without_a_key_log(self) -> None:
        self.played(auto=True)
        (practice.INPUTS / "m.csv.gz").unlink()
        self.assertIsNone(practice._tick())
        self.assertEqual(self.told, [])
        practice._save_active(None)
        self.assertNotIn("idle_s", history.load()[-1]["evidence"])
