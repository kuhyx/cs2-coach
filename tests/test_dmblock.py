"""coach.dmblock (review 1797531901, idea 1): between maps of a DM block short of its minutes the coach
queues again and nudges him, a nudge too when CS2 is not in front for 60 s, and 20 minutes with no
DM end it as partial."""
from __future__ import annotations

import json
import subprocess

import pytest

from coach import cs2ctl, dmblock, dmconsole, dmhint, dmqueue, practice

FRONT, SEND = dmblock.front, dmblock._send  # the real ones: conftest stubs them for every test
A = {"drill": "dm", "started": 1000.0, "stage": "run"}
WEEK = {"maps": [{"min": 10.4}, {"min": 10.5}, {"min": 0.2}, {"min": 10.3}, {"min": 10.4}],
        "weekly": {"of": 9, "played": 4, "kept": 0}}
MENU = {"seen_map": True, "on_map": False, "menu": True, "cs2": True, "ok_time": False, "active_min": 44,
        "need_min": 72.0, "wins": [[1000, 1600], [1700, 3590]], "rules": WEEK}


@pytest.fixture
def queues(monkeypatch: pytest.MonkeyPatch) -> list[tuple[float, bool]]:
    out: list[tuple[float, bool]] = []
    monkeypatch.setattr(dmqueue, "start", lambda t, disconnect: out.append((t, disconnect)))
    return out


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    monkeypatch.setattr(dmblock, "_send", lambda head, body: out.append((head, body)))
    return out


def test_the_line() -> None:
    assert dmblock.line(MENU) == "Map 5/9 · 44/72 min"
    assert dmblock.line(MENU | {"on_map": True}) == "Map 4/9 · 44/72 min"  # his 4th map counts already
    assert dmblock.line(MENU | {"on_map": True, "rules": {"maps": [{"min": 3.0}]}}) == "Map 1 · 44/72 min"
    assert dmblock.line({}) == "Map 1 · 0/0 min"


def test_only_a_short_block_that_saw_dm() -> None:
    assert dmblock.short(A, MENU)
    assert not dmblock.short(A, MENU | {"ok_time": True})  # his minutes are in: practice logs it
    assert not dmblock.short(A, MENU | {"seen_map": False})  # the first queue: dmhint's own nudge
    assert not dmblock.short(A | {"stage": "score"}, MENU)
    assert not dmblock.short(A | {"drill": "xhair"}, MENU)
    assert dmblock.watch(A | {"drill": "xhair"}, MENU, 4000.0) is None


def test_a_map_end_queues_again_once_then_nudges_at_30_and_90_s(queues: list, sent: list) -> None:
    assert dmblock.watch(A, MENU, 3600.0) == (0.0, "loading", "Map 5/9 · 44/72 min")
    assert dmblock.watch(A, MENU, 3619.0)[1] == "loading" and queues == []
    dmqueue._save("trying", 3620.0)
    assert dmblock.watch(A, MENU, 3620.0)[:2] == (20.0, "trying")
    assert queues == [(3620.0, False)]  # in the menu: no disconnect
    dmqueue._save("timeout", 3620.0)
    assert dmblock.watch(A, MENU, 3631.0)[:2] == (31.0, "timeout")
    assert dmblock.watch(A, MENU, 3640.0) and sent == [("Queue now: PLAY > Deathmatch", "Map 5/9 · 44/72 min")]
    dmblock.watch(A, MENU, 3700.0)
    assert len(sent) == 2 and len(queues) == 1
    dmblock.watch(A, MENU, 3800.0)
    assert len(sent) == 2
    nxt = MENU | {"wins": [[1700, 3590], [3700, 4300]]}  # the next map ended: queued again
    assert dmblock.watch(A, nxt, 4310.0)[0] == 0.0 and len(queues) == 1
    assert dmblock.watch(A, nxt, 4330.0) and len(queues) == 2


def test_the_servers_own_map_change_gets_no_click(queues: list) -> None:
    """2026-12-30 14:46: dust2 over, GSI in "menu" for 4 s while mirage loaded, and the coach clicked."""
    on = MENU | {"menu": False}
    assert dmblock.watch(A, MENU, 3600.0)[1] == "loading"
    assert dmblock.watch(A, MENU, 3610.0)[1] == "loading"  # a slow load
    assert dmblock.watch(A, on, 3611.0) is None  # the next map, in warmup: no new window yet
    assert dmblock.watch(A, MENU, 3625.0)[:2] == (0.0, "loading")  # the menu again: its own wait
    assert queues == []


def test_searching_is_no_nudge(queues: list, sent: list) -> None:
    dmblock.watch(A, MENU, 3600.0)
    dmqueue._save("queued", 3620.0)
    assert dmblock.watch(A, MENU, 3620.0)[1] == "queued"
    dmblock.watch(A, MENU, 3700.0)
    assert sent == []


def test_no_queue_on_a_map_or_with_cs2_gone(queues: list) -> None:
    assert dmblock.watch(A, MENU | {"on_map": True}, 3600.0) is None
    assert dmblock.watch(A, MENU | {"menu": False}, 3600.0) is None  # another game's map: no clicks in it
    assert dmblock.watch(A, MENU | {"cs2": False}, 3600.0) is None
    assert queues == []
    assert dmblock.watch(A, MENU | {"wins": []}, 3600.0) and queues == []
    assert dmblock.watch(A, MENU | {"wins": []}, 3620.0) and queues == [(3620.0, False)]


def test_the_strip_says_the_queue_and_the_line(queues: list) -> None:
    assert dmhint.hint(A, MENU, 3600.0) == dmhint.LOADING
    dmqueue._save("trying", 3620.0)
    assert dmhint.hint(A, MENU, 3620.0) == dmhint.QUEUEING  # one sentence: the line goes to his console
    dmqueue._save("queued", 3620.0)
    assert dmhint.hint(A, MENU, 3625.0) == dmhint.SEARCHING
    assert dmhint.hint(A, MENU, 3650.0) == dmhint.SEARCHING
    dmqueue._save("timeout", 3620.0)
    assert dmhint.hint(A, MENU, 3628.0) == dmhint.QUEUE
    dmqueue._save("trying", 3620.0)
    assert dmhint.hint(A, MENU, 3631.0) == dmhint.QUEUE  # 30 s, not searching
    assert dmconsole.LOG.read_text().count("Between maps: Map 5/9 · 44/72 min\n") == 1  # once, however often polled
    assert dmhint.hint(A, MENU | {"on_map": True, "menu": False}, 3700.0) is None


def test_cs2_not_in_front_for_60_s(monkeypatch: pytest.MonkeyPatch, sent: list) -> None:
    front = [False]
    monkeypatch.setattr(dmblock, "front", lambda: front[0])
    on = MENU | {"on_map": True, "menu": False}
    dmblock.watch(A, on, 100.0)
    dmblock.watch(A, on, 159.0)
    assert sent == []
    dmblock.watch(A, on, 160.0)
    dmblock.watch(A, on, 300.0)
    assert sent == [("Back to CS2: your DM block is on", "Map 4/9 · 44/72 min")]  # once while away
    front[0] = True
    dmblock.watch(A, on, 310.0)
    front[0] = False
    dmblock.watch(A, on, 320.0)
    dmblock.watch(A, on, 381.0)
    assert len(sent) == 2  # away again: again
    assert json.loads(dmblock.STATE.read_text())["started"] == 1000.0
    dmblock.watch(A | {"started": 2000.0}, on, 400.0)  # another session: its own state
    assert json.loads(dmblock.STATE.read_text()) == {"started": 2000.0, "away": 400.0}


def test_front(monkeypatch: pytest.MonkeyPatch) -> None:
    out = ["123\n"]

    def run(cmd: list, **kw: object) -> subprocess.CompletedProcess:
        if isinstance(out[0], Exception):
            raise out[0]
        return subprocess.CompletedProcess(cmd, 0, out[0], "")
    monkeypatch.setattr(dmblock.subprocess, "run", run)
    monkeypatch.setattr(cs2ctl, "cs2_window", lambda: "123")
    assert FRONT()
    out[0] = "456\n"
    assert not FRONT()
    out[0] = ""  # no window in front (the desktop): away
    assert not FRONT()
    out[0] = OSError("no xdotool")
    assert FRONT()  # unknown: no nudge


def test_send(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def run(cmd: list, **kw: object) -> None:
        calls.append(cmd)
        if len(calls) > 1:
            raise subprocess.TimeoutExpired(cmd, 5)
    monkeypatch.setattr(dmblock.subprocess, "run", run)
    SEND("head", "body")
    SEND("head", "body")
    assert calls[0][0] == "notify-send" and calls[0][-2:] == ["head", "body"]


def test_twenty_minutes_with_no_dm_end_it(monkeypatch: pytest.MonkeyPatch) -> None:
    ends: list[str] = []
    monkeypatch.setattr(practice, "finish", lambda: ends.append("partial"))
    monkeypatch.setattr(practice, "_save_active", lambda a, why="dropped": ends.append(why))
    assert not dmblock.close(A, MENU, 3590.0 + dmblock.IDLE_S - 1)
    assert not dmblock.close(A, MENU | {"on_map": True}, 9999.0)
    assert not dmblock.close(A, MENU | {"ok_time": True}, 9999.0)
    assert not dmblock.close(A, MENU | {"wins": []}, 9999.0)
    assert dmblock.close(A, MENU | {"cs2": False}, 3590.0 + dmblock.IDLE_S) and ends == ["partial"]

    def nothing() -> None:
        raise practice.PracticeError("unverified")
    monkeypatch.setattr(practice, "finish", nothing)
    assert dmblock.close(A, MENU) and ends == ["partial", "dropped"]  # now: the clock

