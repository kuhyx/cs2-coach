"""coach.dmqueue: the coach clicks CS2's menu into a Deathmatch search, with no fixed waits."""
from __future__ import annotations

import json

from coach import dmdrill, dmqueue, launch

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
    for st, want in (("trying", dmdrill.QUEUEING), ("queued", dmdrill.SEARCHING), ("timeout", dmdrill.QUEUE)):
        dmqueue._save(st, 99.0)
        assert dmdrill.hint(a, menu, now=101.0) == want
    assert dmdrill.hint(a, menu, now=100.0 + dmdrill.NO_QUEUE_S) == dmdrill.NO_QUEUE


def test_launch_queues_only_valve_deathmatch(monkeypatch) -> None:
    started = []
    monkeypatch.setattr(dmqueue, "start", lambda t, disconnect: started.append(disconnect))
    for running in (False, True):
        monkeypatch.setattr(launch, "_client", lambda t, r=running: "running" if r else "launched")
        launch.launch({"mode": "deathmatch", "cmd": None})
        launch.launch({"mode": "deathmatch", "cmd": "map de_dust2"})  # a DM map of ours: no queue
        launch.launch({"mode": None, "cmd": None})
    assert started == [False, True]  # CS2 already up: leave any map first


def test_start_runs_in_the_background() -> None:
    dmqueue.start(1.0, False).join(2)  # conftest: run() is a no-op here
