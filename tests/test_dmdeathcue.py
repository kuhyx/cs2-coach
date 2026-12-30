"""coach/dmdeathcue.py: from a death until his next first shot the DM strip names his main fault."""
from __future__ import annotations

import threading
from pathlib import Path

import pytest

from coach import dmfault, dmhint, dmlast, dmlate, dmqueue, dmslump, dmwatch
from tests.test_dmslump import dying, post
from tests.test_dmstrip import dmstrip

AD = {"fault": "ad", "fault_n": 9, "early": 7, "early_how": "release"}
SHOT, CUE = "0 still, 1/5", "Tap A↔D 7/20"


def live(recent, drill: str = "dm") -> dict:
    return {"drill": drill, "started": 50.0, "evidence": {"on_map": True, "rules": {"rule": "tap", "recent": recent}}}


def poll(st: dict, monkeypatch: pytest.MonkeyPatch, *answers: dict | None) -> None:
    """follow() over these answers of the coach."""
    stop, left = threading.Event(), list(answers)

    def one() -> dict | None:
        if len(left) == 1:
            stop.set()
        return left.pop(0)
    monkeypatch.setattr(dmstrip, "poll", one)
    monkeypatch.setattr(dmstrip, "POLL_MS", 0)
    dmstrip.follow(st, stop)


def strip(monkeypatch: pytest.MonkeyPatch, deaths: int, recent: dict | None = AD) -> dict:
    """The strip's state after one poll, a first shot at 90 and these deaths, one a second from 97."""
    st: dict = {"misses": 0, "on": True, "text": SHOT, "shot_at": 90}
    poll(st, monkeypatch, live(recent))
    for smp in dying(deaths, t=96):
        dmslump.see(st, smp)
    return st


def test_dead_he_reads_his_fault_until_his_next_first_shot(monkeypatch: pytest.MonkeyPatch) -> None:
    st = strip(monkeypatch, 0)
    assert dmstrip.line(st) == SHOT  # alive
    dmslump.see(st, post(97, 0, 1))
    assert dmstrip.line(st) == CUE and dmstrip.colour(CUE) == "#e0a030"
    dmslump.see(st, post(99, 1, 1))  # a kill without a first shot (a nade): the fault is as true
    assert dmstrip.line(st) == CUE
    st["shot_at"] = 100
    assert dmstrip.line(st) == SHOT


def test_with_no_fault_over_the_limit_the_shot_line_stays(monkeypatch: pytest.MonkeyPatch) -> None:
    assert dmstrip.line(strip(monkeypatch, 1, None)) == SHOT
    assert dmstrip.line(strip(monkeypatch, 1, {"fault": "release", "fault_n": 3})) == SHOT  # 15 %: not over it
    st: dict = {"text": SHOT, "shot_at": 90}  # no poll yet
    for smp in dying(1, t=96):
        dmslump.see(st, smp)
    assert dmstrip.line(st) == SHOT


def test_slump_empty_spray_and_the_wrong_gun_come_first(monkeypatch: pytest.MonkeyPatch) -> None:
    assert dmstrip.line(strip(monkeypatch, 4)) == CUE
    assert dmstrip.line(strip(monkeypatch, 5)) == "SLUMP 5"
    st = strip(monkeypatch, 1)
    st["spray"] = (95.0, 14, None)
    assert dmstrip.line(st) == "SPRAY 14"
    st["empty"] = (95.5, None)
    assert dmstrip.line(st) == "EMPTY 0"  # over SPRAY, as while he is alive
    st |= {"warn": "BUY M4A1-S", "warn_gun": "weapon_mp9", "gun": "weapon_mp9"}
    assert dmstrip.line(st) == "BUY M4A1-S"
    st |= {"warn": None, "spray": (89.0, 14, None), "empty": (89.0, None)}  # older than his last first shot
    assert dmstrip.line(st) == CUE


def test_a_missed_poll_keeps_the_fault_and_another_drill_clears_it(monkeypatch: pytest.MonkeyPatch) -> None:
    st = strip(monkeypatch, 1)
    poll(st, monkeypatch, None)
    assert dmstrip.line(st) == CUE
    poll(st, monkeypatch, live(AD | {"early_how": "counter"}))
    assert dmstrip.line(st) == "Wait 7/20"
    poll(st, monkeypatch, live([1, 2], drill="spray"))  # its "recent" is no DM window
    assert st["cue"] is None and dmstrip.line(st) == SHOT
    poll(st, monkeypatch, live(AD), {"drill": "dm"})  # a session before its first look
    assert st["cue"] is None


def test_the_next_session_starts_without_the_last_ones_death(monkeypatch: pytest.MonkeyPatch) -> None:
    st = strip(monkeypatch, 1) | {"session": 50.0}
    dmwatch.fresh(st, dmlast.Live(), dmlate.Watch())
    assert dmstrip.line(st) == CUE  # the same session
    st["started"] = 60.0
    dmwatch.fresh(st, dmlast.Live(), dmlate.Watch())
    assert st["text"] is None and dmstrip.line(st) == st["seed"] != CUE


def test_from_his_posts_and_clicks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dmqueue, "LAST", tmp_path / "last_gsi.json")
    monkeypatch.setattr(dmwatch, "STATE", tmp_path / "dmwatch.json")
    st: dict = {"misses": 0}
    poll(st, monkeypatch, live(AD))
    shots, watch = dmlast.Live(), dmlate.Watch()
    for smp in dying(1, t=100):
        dmqueue.note(smp | {"hp": 100, "gun": "weapon_ak47", "ammo": 30})
        dmstrip.late(st, shots, watch)
    assert dmstrip.line(st) == CUE
    shots.sim.dead = True
    dmstrip.heard(st, shots, watch, (1000, "b+", "1"))  # a click while dead is no first shot
    assert dmstrip.line(st) == CUE
    dmstrip.heard(st, shots, watch, (1050, "b-", "1"))
    shots.sim.dead = False
    dmstrip.heard(st, shots, watch, (3000, "b+", "1"))
    assert dmstrip.line(st).endswith("still, 0/1")


def test_the_words_are_the_coachs_own_cue(monkeypatch: pytest.MonkeyPatch) -> None:
    recent = dmhint.recent([(float(i), "release" if i < 9 else "still") for i in range(20)])
    assert dmstrip.line(strip(monkeypatch, 1, recent)) == dmfault.cue(recent) == "Counter 9/20: A↔D"
