"""While a drill starts, the app gets one sentence: what is starting, and when the coach restarts
CS2 by itself (review 1798830540: two trade starts aborted at 71 and 54 s, the restart due at 90)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import cs2ctl, gui_data, offline, practice, rejoin, serverdrills, startstages, startwait

T = 1000.0
COLD = {"drill": "trade", "server": "s", "ready_t": T, "started": T, "how": "launched"}
WARM = COLD | {"how": "steam"}
BOOT = {"seen_map": False, "cs2": False, "gsi": False, "joined": False}
MENU = BOOT | {"cs2": True, "gsi": True}


@pytest.fixture(autouse=True)
def srv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(serverdrills, "folder", lambda drill: tmp_path)
    return tmp_path


def _wait(monkeypatch: pytest.MonkeyPatch, a: dict, ev: dict, at: float) -> str | None:
    monkeypatch.setattr(practice, "_load_active", lambda: a)
    monkeypatch.setattr(startwait.time, "time", lambda: at)
    live = startwait.live({"drill": a["drill"], "stage": "run", "evidence": ev})
    assert live
    return live.get("wait")


def test_a_cold_start_counts_down_to_the_restart(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _wait(monkeypatch, COLD, BOOT, T) == "CS2 is starting, auto-restart in 90 s"
    booting = BOOT | {"cs2": True}  # the process is up, no post from its menu yet
    assert _wait(monkeypatch, COLD, booting, T + 20) == "CS2 is starting, auto-restart in 70 s"
    # the review's two aborts
    assert _wait(monkeypatch, COLD, MENU, T + 54) == "Joining the server, auto-restart in 36 s"
    assert _wait(monkeypatch, COLD, MENU, T + 71.4) == "Joining the server, auto-restart in 19 s"
    assert _wait(monkeypatch, COLD, MENU, T + 90) == "Restarting CS2"
    assert _wait(monkeypatch, COLD, MENU, T + 104) == "Restarting CS2"  # until the upkeep round


def test_ignored_join_links_bring_the_restart_forward(monkeypatch: pytest.MonkeyPatch) -> None:
    stages = {"sid": "s", "window_t": T + 5, "links_sent": 1}
    startstages.FILE.write_text(json.dumps(stages))
    assert _wait(monkeypatch, COLD, MENU, T + 24) == "Joining the server, auto-restart in 66 s"
    startstages.FILE.write_text(json.dumps(stages | {"links_sent": rejoin.LINKS}))
    assert _wait(monkeypatch, COLD, MENU, T + 25) == "Joining the server, auto-restart in 30 s"
    assert _wait(monkeypatch, COLD, MENU, T + 5 + rejoin.WINDOW_S) == "Restarting CS2"


def test_cs2_up_before_is_joined_sooner_restarted(monkeypatch: pytest.MonkeyPatch) -> None:
    linked = MENU | {"gsi": False}  # a warm CS2 counts as up with or without its posts
    assert _wait(monkeypatch, WARM, linked, T + 5) == "Joining the server, auto-restart in 40 s"
    assert _wait(monkeypatch, WARM, BOOT, T + 5) == "CS2 is starting, auto-restart in 40 s"


def test_after_a_restart_the_closed_cs2s_last_post_does_not_count(monkeypatch: pytest.MonkeyPatch) -> None:
    once = WARM | {"rejoins": 1, "rejoin_t": T + 45}
    assert _wait(monkeypatch, once, MENU, T + 55) == "CS2 is starting, auto-restart in 80 s"
    assert _wait(monkeypatch, once, MENU, T + 95) == "Joining the server, auto-restart in 40 s"


def test_restarts_spent_the_offline_version_still_restarts_cs2(monkeypatch: pytest.MonkeyPatch) -> None:
    spent = COLD | {"rejoins": rejoin.TRIES, "rejoin_t": T + 200}
    assert _wait(monkeypatch, spent, MENU, T + 260) == "Joining the server, auto-restart in 30 s"
    gone = spent | {"offline_t": T + 290, "server": None}  # moved there: nothing restarts any more
    assert _wait(monkeypatch, gone, BOOT, T + 300) == "CS2 is starting"
    assert _wait(monkeypatch, gone, MENU, T + 340) == "Loading the map"


def test_in_on_the_server_and_other_kinds_of_start(monkeypatch: pytest.MonkeyPatch, srv: Path) -> None:
    (srv / "ready.json").write_text(json.dumps({"session": "s", "t": T, "joined": True}))
    assert _wait(monkeypatch, COLD, MENU | {"joined": True}, T + 40) == "Loading the map"
    workshop = {"drill": "xhair", "started": T, "how": "netcon", "server": None, "mode": None}
    assert _wait(monkeypatch, workshop, MENU, T + 5) == "Loading the map"
    dm = workshop | {"drill": "dm", "mode": "deathmatch", "how": "running"}
    assert _wait(monkeypatch, dm, MENU, T + 5) == "Joining the server"
    assert _wait(monkeypatch, dm | {"drill": "match", "mode": "competitive"}, MENU, T + 5) == "Waiting for your match"


def test_a_hotkey_switch_counts_down_as_practice_restarts_it(monkeypatch: pytest.MonkeyPatch) -> None:
    a = {"drill": "xhair", "started": T, "how": "hotkey", "server": None}
    assert _wait(monkeypatch, a, MENU, T + 5) == "Loading the map, auto-restart in 40 s"
    assert _wait(monkeypatch, a, MENU, T + practice.SWITCH_GRACE) == "Restarting CS2"
    monkeypatch.setattr(practice, "_save_active", lambda x: None)
    monkeypatch.setattr(cs2ctl, "quit_cs2", lambda: False)
    for at, due in ((T + practice.SWITCH_GRACE - 1, False), (T + practice.SWITCH_GRACE, True)):
        monkeypatch.setattr(practice.time, "time", lambda at=at: at)
        assert startwait._switch_due(a, MENU, at) is due
        assert practice._relaunch_if_stuck(dict(a), MENU) is due  # the same rule


def test_the_countdown_is_the_restart_rules_own(monkeypatch: pytest.MonkeyPatch) -> None:
    a = COLD | {"started": T + 0.4}
    for at in (T, T + 12.7, T + 89.9, T + 90.4):
        n = startwait.restart_in(a, MENU, at)
        assert n is not None and rejoin.due(a, MENU, at + n) and (n == 0 or not rejoin.due(a, MENU, at + n - 1))
    assert startwait.restart_in(a | {"how": "e2e"}, MENU, T) is None  # the bot e2e is never restarted
    assert startwait.RULES[:2] == (rejoin.due, offline.due)


def test_on_the_map_or_not_starting_nothing_is_added(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(practice, "_load_active", lambda: COLD)
    assert startwait.live(None) is None
    for live in ({"stage": "run", "evidence": {"seen_map": True}},  # on it, or left again
                 {"stage": "score", "evidence": {"seen_map": False}}):
        assert startwait.live(live) == live
    monkeypatch.setattr(practice, "_load_active", lambda: None)  # ended in between
    gone = {"stage": "run", "evidence": {"seen_map": False}}
    assert startwait.live(gone) == gone


def test_the_apps_state_carries_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "active.json").write_text(json.dumps(COLD | {"stage": "run"}))
    monkeypatch.setattr(practice, "ACTIVE", tmp_path / "active.json")
    monkeypatch.setattr(startwait.time, "time", lambda: T + 54)
    monkeypatch.setattr(practice, "live", lambda: {"drill": "trade", "stage": "run", "evidence": MENU})
    assert gui_data.state()["active"]["wait"] == "Joining the server, auto-restart in 36 s"
