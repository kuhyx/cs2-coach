"""coach.dmqueue: the coach clicks CS2's menu into a Deathmatch search, with no fixed waits."""
from __future__ import annotations

import json
import time
from unittest import mock

import pytest

from coach import dmhint, dmqueue, launch

SPAWN = dmqueue._spawn  # the real one (conftest stubs it per test)

GEO = (0, 0, 3840, 2160)
GREEN, RED, BLUE, WHITE, GREY = (11, 132, 11), (144, 39, 15), (124, 202, 238), (242, 242, 242), (96, 98, 98)


class Menu:
    """A fake CS2 menu: PLAY opens the play menu, the tabs pick deathmatch, GO starts the search.
    `loading` polls pass before a PLAY click does anything (CS2 still starting)."""

    def __init__(self, loading: int = 0, dm: bool = False) -> None:
        self.loading, self.open, self.dm, self.searching, self.clicks = loading, False, dm, False, []

    def grab(self, x: int, y: int) -> tuple[int, int, int]:
        go_y, row_y = dmqueue.at(GEO, dmqueue.GO)[1], dmqueue.at(GEO, (0, dmqueue.DM_ROW[2]))[1]
        if y == go_y:
            return RED if self.searching else GREEN if self.open else GREY
        if y == row_y:
            return BLUE if self.open and self.dm and x % 7 == 0 else WHITE
        raise AssertionError((x, y))

    def click(self, x: int, y: int) -> None:
        name = next(k for k in ("PLAY", "MATCHMAKING", "DEATHMATCH", "GO") if dmqueue.at(GEO, getattr(dmqueue, k)) == (x, y))
        self.clicks.append(name)
        if name == "PLAY":
            self.loading -= 1
            self.open = self.loading < 0
        elif name == "DEATHMATCH":
            self.dm = True
        elif name == "GO":
            self.searching = True


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += s


def drive(menu: Menu, geo=lambda: GEO, **kw) -> tuple[str, Clock]:
    c = Clock()
    return dmqueue.drive(geo, menu.grab, menu.click, now=c.now, sleep=c.sleep, **kw), c


def test_colors() -> None:
    assert [dmqueue.color([c]) for c in (GREEN, RED, BLUE, WHITE, GREY)] == ["green", "red", "blue", "other", "other"]
    assert dmqueue.color([]) == "other"
    assert dmqueue.at((100, 0, 1920, 1080), dmqueue.GO) == (100 + 1685, 1032)  # his 4K points, half size


def test_menu_up_queues_in_a_few_polls() -> None:
    m = Menu()
    how, c = drive(m)
    assert how == "queued" and m.clicks == ["PLAY", "MATCHMAKING", "DEATHMATCH", "GO"]
    assert c.t < 0.1  # instant: no fixed waits


def test_deathmatch_already_picked_goes_straight_to_go() -> None:
    m = Menu(dm=True)
    assert drive(m)[0] == "queued" and m.clicks == ["PLAY", "GO"]


def test_loading_cs2_gets_play_again_but_not_every_poll() -> None:
    m = Menu(loading=3)
    how, c = drive(m)
    assert how == "queued" and m.clicks.count("PLAY") == 4
    assert 3 * dmqueue.PLAY_EVERY <= c.t < 3 * dmqueue.PLAY_EVERY + 0.2


def test_go_turns_red_a_moment_later_without_more_clicks() -> None:
    m = Menu(dm=True)
    late = {"n": 3}
    grab = m.grab

    def slow(x: int, y: int) -> tuple[int, int, int]:
        if m.searching and late["n"] > 0 and y == dmqueue.at(GEO, dmqueue.GO)[1]:
            late["n"] -= 1
            return GREEN
        return grab(x, y)
    m.grab = slow
    assert drive(m)[0] == "queued" and m.clicks == ["PLAY", "GO"]


def test_red_before_our_go_is_a_loading_screen_not_a_search() -> None:
    m = Menu()
    m.searching = True
    how, _ = drive(m, timeout=1.0)
    assert how == "timeout" and set(m.clicks) == {"PLAY"}


def test_no_window_waits_and_gives_up() -> None:
    m = Menu()
    how, c = drive(m, geo=lambda: None, timeout=1.0)
    assert how == "timeout" and m.clicks == [] and c.t >= 1.0


def test_not_16_9_is_left_to_him() -> None:
    m = Menu()
    assert drive(m, geo=lambda: (0, 0, 1280, 1024), timeout=1.0)[0] == "aspect" and m.clicks == []
    sizes = iter([(0, 0, 1024, 768)] * 3)  # the start-up window, then his 4K
    assert drive(Menu(), geo=lambda: next(sizes, GEO))[0] == "queued"


def test_state_belongs_to_the_session_launched_just_before() -> None:
    assert dmqueue.state(100.0) is None  # nothing written
    dmqueue._save("queued", 95.0)
    assert dmqueue.state(100.0) == "queued"
    assert dmqueue.state(95.0 + dmqueue.SAME_S + 1) is None and dmqueue.state(90.0) is None
    dmqueue.STATE.write_text("{")
    assert dmqueue.state(100.0) is None
    dmqueue.STATE.write_text(json.dumps({"state": "queued"}))
    assert dmqueue.state(100.0) is None


def test_hint_follows_the_queue() -> None:
    a, menu = {"drill": "dm", "started": 100.0}, {"seen_map": False}
    for st, want in (("trying", dmhint.QUEUEING), ("queued", dmhint.SEARCHING), ("timeout", dmhint.QUEUE)):
        dmqueue._save(st, 99.0)
        assert dmhint.hint(a, menu, now=101.0) == want
    assert dmhint.hint(a, menu, now=100.0 + dmhint.NO_QUEUE_S) == dmhint.NO_QUEUE


def test_launch_queues_only_valve_deathmatch(monkeypatch) -> None:
    started = []
    monkeypatch.setattr(dmqueue, "start", lambda t, disconnect: started.append(disconnect))
    for running in (False, True):
        monkeypatch.setattr(launch, "_client", lambda t, r=running: "running" if r else "launched")
        launch.launch({"mode": "deathmatch", "cmd": None})
        launch.launch({"mode": "deathmatch", "cmd": "map de_dust2"})  # a DM map of ours: no queue
        launch.launch({"mode": None, "cmd": None})
    assert started == [False, True]  # CS2 already up: leave any map first


def test_start_in_a_deathmatch_neither_queues_nor_disconnects(monkeypatch) -> None:
    """kuhy, 2026-12-21: a new DM session sent `disconnect` to the DM he was playing."""
    started = []
    monkeypatch.setattr(dmqueue, "start", lambda t, disconnect: started.append(disconnect))
    monkeypatch.setattr(launch, "_client", lambda t: "running")
    dmqueue.note({"t": time.time(), "map": "de_inferno", "mode": "deathmatch"})
    assert launch.launch({"mode": "deathmatch", "cmd": None}) == "running" and started == []
    dmqueue.note({"t": time.time(), "map": None, "mode": None})  # in the menu now: queue as before
    launch.launch({"mode": "deathmatch", "cmd": None})
    assert started == [True]


def test_in_dm_needs_a_fresh_deathmatch_post(tmp_path) -> None:
    p = tmp_path / "g.json"
    assert not dmqueue.in_dm(p)  # no post yet
    for smp, wall, want in (({"t": 100.0, "map": "de_dust2", "mode": "deathmatch"}, 110.0, True),
                            ({"t": 100.0, "map": "de_dust2", "mode": "deathmatch"}, 200.0, False),  # GSI silent
                            ({"t": 100.0, "map": "de_dust2", "mode": "competitive"}, 110.0, False),
                            ({"t": 100.0, "map": None, "mode": "deathmatch"}, 110.0, False)):
        p.write_text(json.dumps(smp))
        assert dmqueue.in_dm(p, lambda w=wall: w) is want


def test_note_survives_an_unwritable_folder(monkeypatch, tmp_path) -> None:
    (tmp_path / "f").write_text("")
    monkeypatch.setattr(dmqueue, "LAST", tmp_path / "f" / "last.json")  # its parent is a file
    dmqueue.note({"t": 1.0, "map": "x", "mode": "deathmatch"})
    assert not dmqueue.in_dm()


def test_start_runs_in_the_background(monkeypatch) -> None:
    spawned: list[list[str]] = []
    monkeypatch.setattr(dmqueue, "_spawn", spawned.append)
    monkeypatch.setattr(dmqueue.shutil, "which", lambda name: "/usr/bin/" + name)
    assert dmqueue.start(1.5, True) is None and dmqueue.start(2.0, False) is None
    assert [c[-2:] for c in spawned] == [["1.5", "--disconnect"], ["coach.dmqueue", "2.0"]]
    assert spawned[0][:len(dmqueue.cs2ctl.OWN_SCOPE)] == dmqueue.cs2ctl.OWN_SCOPE  # outlives the coach
    monkeypatch.setattr(dmqueue.shutil, "which", lambda name: None)
    dmqueue.start(1.0, False).join(2)  # no systemd-run: a thread (conftest: run() is a no-op here)


def test_spawn_detaches(monkeypatch) -> None:
    popen = mock.Mock()
    monkeypatch.setattr(dmqueue.subprocess, "Popen", popen)
    SPAWN(["x"])
    assert popen.call_args.kwargs["start_new_session"] and popen.call_args.kwargs["cwd"] == dmqueue.ROOT


def test_main_runs_the_queue(monkeypatch) -> None:
    ran: list[tuple[float, bool]] = []
    monkeypatch.setattr(dmqueue, "run", lambda started, disconnect: ran.append((started, disconnect)) or "queued")
    assert dmqueue.main(["1.5", "--disconnect"]) == "queued" and dmqueue.main(["2"]) == "queued"
    assert ran == [(1.5, True), (2.0, False)]
    for bad in ([], ["1", "--x"], ["1", "--disconnect", "x"]):
        with pytest.raises(SystemExit):
            dmqueue.main(bad)


def test_on_a_map_it_never_clicks() -> None:
    """kuhy, 2026-12-21: a queue left running clicked PLAY into his live DM, moving his mouse."""
    m = Menu()
    how, _ = drive(m, in_map=lambda: True, timeout=5.0)
    assert how == "in_map" and m.clicks == []


def test_a_map_that_appears_mid_queue_stops_the_clicks() -> None:
    m, polls = Menu(loading=99), iter(range(10**6))
    how, _ = drive(m, in_map=lambda: next(polls) > 60, timeout=60.0)
    assert how == "in_map" and set(m.clicks) <= {"PLAY"} and 1 <= len(m.clicks) <= 3


def _sample(tmp_path, rows):
    p = tmp_path / "s.jsonl"
    p.write_text("\n".join(json.dumps(s) for s in rows) + "\n")
    return p


def test_on_map_reads_the_newest_fresh_sample_after_the_start(tmp_path) -> None:
    rows = [{"t": 100.0, "map": "de_dust2"}, {"t": 130.0, "map": "de_inferno"}]
    p = _sample(tmp_path, rows)
    assert dmqueue.on_map(120.0, p, wall=lambda: 140.0)           # live map after the start
    assert not dmqueue.on_map(131.0, p, wall=lambda: 140.0)       # the map he was leaving
    assert not dmqueue.on_map(120.0, p, wall=lambda: 200.0)       # GSI silent: no signal
    p = _sample(tmp_path, rows + [{"t": 135.0, "map": None}])     # in the menu now
    assert not dmqueue.on_map(120.0, p, wall=lambda: 140.0)


def test_on_map_without_samples_is_not_on_a_map(tmp_path) -> None:
    assert not dmqueue.on_map(0.0, tmp_path / "none.jsonl")
    (tmp_path / "e.jsonl").write_text("")
    assert not dmqueue.on_map(0.0, tmp_path / "e.jsonl")


def test_gun_and_health_of_the_last_post(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(dmqueue, "LAST", tmp_path / "last.json")
    assert dmqueue.gun_hp() == (None, None)  # none yet
    dmqueue.note({"t": 1.0, "map": "x", "mode": "deathmatch", "gun": "weapon_ak47", "hp": 55})
    assert dmqueue.gun_hp() == ("weapon_ak47", 55)
    assert dmqueue.gun_hp(tmp_path / "none.json") == (None, None)
    dmqueue.note({"t": 2.0, "map": "x", "mode": "deathmatch", "gun": "weapon_deagle", "hp": 80, "me": False})
    assert dmqueue.gun_hp() == ("weapon_deagle", 0)  # watching his killer: he is dead
