"""A Rule DM block ends with its map (review 1798641538: a whole map, 10.1 live min and 90 first
shots, was logged partial because the block asked for 15)."""
from __future__ import annotations

import json
from unittest import mock

import pytest
import test_practice  # its fixtures; a module import, so its tests are not collected twice here

from coach import dmblock, refill
from coach import practice as P

A = {"drill": "dm", "started": 0.0, "stage": "run", "modes": ["deathmatch"]}
EV = {"active_min": 9, "need_min": 10, "seen_map": True, "ok_shots": True, "gsi": True, "cs2": True,
      "on_map_min": 9.0}
DONE = {"map_done": True, "ok_time": True, "verified": True}


def smp(t: float, phase: str = "live", mode: str = "deathmatch", mp: str | None = "de_dust2") -> dict:
    return {"t": t, "map": mp, "mode": mode if mp else None, "phase": phase if mp else None}


def menu(t: float) -> dict:
    return smp(t, mp=None)


def ends(*samples: dict, now: float = 700.0, a: dict = A, **ev: object) -> dict:
    return dmblock.ends(a, EV | ev, list(samples), now)


@pytest.mark.parametrize("phase", ["gameover", "warmup"])
def test_the_vote_or_the_next_warmup_ends_a_block_with_8_active_minutes(phase: str) -> None:
    assert ends(smp(600), smp(610, phase)) == DONE
    assert ends(smp(600), smp(610, phase), active_min=8) == DONE
    assert ends(smp(600), smp(610, phase), active_min=7) == {}


def test_no_shots_or_no_map_is_not_done() -> None:  # it would sit there, ok_time set, never queued or ended
    assert ends(smp(600), smp(610, "gameover"), ok_shots=False) == {}
    assert ends(smp(600), smp(610, "gameover"), seen_map=False) == {}


def test_the_menu_counts_only_after_the_next_maps_load() -> None:
    """A new block started while the next map loads would `disconnect` him from it."""
    loading = (smp(600), smp(610, "gameover"), menu(615))
    assert "map_done" not in ends(*loading, now=629)
    assert ends(*loading, now=630) == DONE
    assert ends(smp(600), menu(615), now=630) == DONE  # dropped to the menu with no vote
    assert "map_done" not in ends(smp(600), menu(615), now=619)


def test_a_warmup_before_any_live_play_ends_nothing() -> None:
    assert "map_done" not in ends(smp(10, "warmup"), smp(20, "warmup"))
    assert ends()["hold"] is False


def test_another_modes_map_is_no_map_end() -> None:
    """A queue started there would disconnect him from his match."""
    got = ends(smp(600), smp(700, "warmup", "competitive", "de_mirage"), active_min=11)
    assert got == {"elsewhere": True, "hold": False}


def test_a_block_with_its_minutes_waits_for_the_maps_end_15_at_most() -> None:
    on = (smp(600), smp(690))
    assert ends(*on, active_min=10)["hold"] is True
    assert ends(*on, active_min=14)["hold"] is True
    assert ends(*on, active_min=9)["hold"] is False  # still short: nothing to hold
    assert ends(*on, active_min=15)["hold"] is False
    assert ends(*on, active_min=11, on_map_min=15.0)["hold"] is False  # idle on the map: its 15 are up
    assert ends(*on, active_min=10, cs2=False)["hold"] is False
    assert ends(*on, active_min=10, gsi=False)["hold"] is False
    assert ends(smp(685), menu(690), now=700, active_min=7, need_min=6)["hold"] is True  # loading
    assert "hold" not in ends(smp(685), menu(690), now=710, active_min=7, need_min=6)  # he left


def test_only_dm() -> None:
    assert dmblock.ends(A | {"drill": "xhair"}, EV, [smp(600), smp(610, "gameover")], 700) == {}


def test_a_held_block_is_neither_logged_nor_ended() -> None:
    with mock.patch.object(dmblock.dmstep, "console"):
        assert dmblock.close(A, {"hold": True}) is True
        assert dmblock.close(A, {"hold": False, "ok_time": True}) is False


def test_the_map_a_block_is_held_for_prints_no_halves_yet() -> None:
    """Held, the block has its minutes, which coach.dmstep reads as the map's end."""
    half = {"s": 200, "first_shots": 90, "kills": 1, "deaths": 1, "hs_pct": 0, "life_s": 9, "moving_pct": 20,
            "counter_of_moving_stops_pct": 30}
    ev = {"verified": True, "rules": {"maps": [{"min": 10, "halves": [half, half]}]}}
    with mock.patch.object(dmblock.dmstep.dmconsole, "once") as said:
        dmblock.close(A, ev | {"hold": True})
        assert said.call_count == 0
        dmblock.close(A, ev | {"hold": False, "ok_time": True})
        assert said.call_count == 1


def test_nothing_starts_after_he_left() -> None:
    a = A | {"date": "2026-12-30", "block": None, "then": None}
    assert refill.after(a, {"cs2": False}, lambda d: {}) is None
    assert refill.after(a, {"cs2": True, "elsewhere": True}, lambda d: {}) is None


def test_the_minutes_short_are_the_next_block_even_of_a_one_block_day() -> None:
    a = A | {"date": "2026-12-30", "block": None, "then": None, "map": None}
    day = {"items": [{"drill": "dm", "minutes": 2, "drilled": False}]}
    with mock.patch.object(refill.plan, "today", return_value=day), \
            mock.patch.object(refill.history, "cleared_maps", return_value=[]), \
            mock.patch.object(refill.serverdrills, "get", return_value=None):
        assert refill.after(a, {"cs2": True, "map_done": True}, lambda d: {}) == ["dm", None, 2, []]
        assert refill.after(a, {"cs2": True}, lambda d: {}) == "dm"


class MapEndSessionTest(test_practice.PracticeTest):
    """Through practice's tick, from the input log and GSI posts."""

    def play(self, minutes: float, *after: str) -> None:
        self.session("dm", "de_dust2", "deathmatch", minutes, 3, kills_per_min=3)
        rows = [json.loads(x) for x in P.SAMPLES.read_text().splitlines()]
        end = rows[-1]["t"]
        rows += [rows[-1] | {"t": end + 10 * (i + 1), "phase": p} for i, p in enumerate(after)]
        P.SAMPLES.write_text("".join(json.dumps(s) + "\n" for s in rows))

    def test_nine_minutes_and_the_maps_end_logs_the_block(self) -> None:
        with mock.patch.object(P.dmdrill, "OUT", self.tmp / "dm"), \
                mock.patch.object(P.history, "HISTORY", self.tmp / "h.jsonl"):
            self.play(9, "gameover")
            after = P._tick()
            row = P.history.load(self.tmp / "h.jsonl")[-1]
        assert after is not None
        assert row["why"] == "logged"
        ev = row["evidence"]
        assert (ev["active_min"], ev["need_min"], ev["map_done"], ev["verified"]) == (9, 10, True, True)
        assert P.live() is None

    def test_nine_minutes_mid_map_stay_open(self) -> None:
        with mock.patch.object(P.dmdrill, "OUT", self.tmp / "dm"):
            self.play(9)
            assert P._tick() is None
        assert P.live() is not None


for name in [n for n in dir(test_practice.PracticeTest) if n.startswith("test_")]:
    setattr(MapEndSessionTest, name, None)  # the base's own tests run in its file
