"""coach.menujoin: the join link goes when CS2 says menu (idea 1798830694-0). A fake clock, real files."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from coach import cs2ctl, cs2procs, dmqueue, launch, menujoin, peekserver, serverdrills

STARTED_AT = menujoin.started_at  # the real one: conftest stubs it out
# as his join of 2027-01-01 20:25 printed on the server (address replaced)
HANDSHAKE = "01/01 20:25:27 [Server] Receiving C2S_CONNECT [protocol 14202 0 auth 3] from 127.0.0.1:5\n"
CONNECT = "01/01 20:25:27 [Server] CServerSideClientBase::Connect( name='k', userid=3, fake=0, connectiontypeflags=2 )\n"


class World:
    """CS2 and the server by the second: `posts` {from: map or None} are GSI posts, one a second
    later each; `console` {at: line} are the server's; links are recorded."""

    def __init__(self, mp: pytest.MonkeyPatch, window: float | None = 5.0, up: float | None = None) -> None:
        self.now, self.links, self.posts, self.console = 1000.0, [], {}, {}
        self.window, self.joined_at = window, None
        peekserver.console_log().parent.mkdir(parents=True, exist_ok=True)
        peekserver.console_log().write_text(HANDSHAKE)  # an earlier join's
        mp.setattr(menujoin.time, "time", lambda: self.now)  # the one `time` module: launch's too
        mp.setattr(menujoin.time, "sleep", self.sleep)
        mp.setattr(menujoin, "started_at", lambda: up)
        mp.setattr(cs2ctl, "cs2_window", lambda visible=True: "1" if window is not None and self.at >= window else None)
        mp.setattr(cs2ctl, "cs2_running", lambda: True)
        mp.setattr(serverdrills, "ready_session", lambda drill: "s1")
        mp.setattr(serverdrills, "joined", lambda drill, sid: self.joined_at is not None and self.at >= self.joined_at)
        mp.setattr(launch, "_steam_url", lambda url: self.links.append(self.at))

    @property
    def at(self) -> float:
        return self.now - 1000.0

    def sleep(self, s: float) -> None:
        before, self.now = self.at, self.now + s
        for t, line in self.console.items():
            if before < t <= self.at:
                with peekserver.console_log().open("a") as f:
                    f.write(line)
        began = [t for t in self.posts if t <= self.at]
        if began and int(self.at) != int(before):  # CS2's posts go on while it is up
            dmqueue.LAST.write_text(json.dumps({"t": self.now, "map": self.posts[max(began)]}))

    def run(self) -> list[float]:
        launch._connect_when_up("steam://connect/127.0.0.1:1/pw", "trade")
        return self.links


def test_the_link_goes_a_second_after_the_menu_post_then_every_8_s_until_a_map_shows(monkeypatch) -> None:
    w = World(monkeypatch)
    w.posts = {20: None, 42: "de_dust2"}
    assert w.run() == [21.0, 29.0, 37.0]


def test_a_menu_post_needs_no_window(monkeypatch) -> None:
    w = World(monkeypatch, window=None)  # review 1798830694: no window was found at all
    w.posts, w.joined_at = {40: None}, 45
    assert w.run() == [41.0]


def test_without_a_post_the_link_goes_20_s_after_the_window_then_as_before(monkeypatch) -> None:
    w = World(monkeypatch)
    assert w.run() == [25.0, 45.0, 65.0, 85.0, 105.0, 125.0]  # 6 links, 20 s apart, as before


def test_a_link_sent_before_the_menu_goes_again_as_soon_as_cs2_says_menu(monkeypatch) -> None:
    w = World(monkeypatch)
    w.posts, w.joined_at = {30: None}, 40
    assert w.run() == [25.0, 31.0, 39.0]


def test_the_menu_links_cover_the_same_two_minutes(monkeypatch) -> None:
    w = World(monkeypatch)
    w.posts = {10: None}
    links = w.run()
    assert links[:3] == [11.0, 19.0, 27.0]
    assert len(links) == 15 and links[-1] == 123.0


def test_a_cs2_long_up_still_gets_it_8_s_after_its_window(monkeypatch) -> None:
    w = World(monkeypatch, window=0, up=1000.0 - 900)
    w.posts, w.joined_at = {0: None}, 20
    assert w.run() == [8.0, 16.0]


def test_a_cs2_started_before_the_joiner_counts_as_just_started(monkeypatch) -> None:
    w = World(monkeypatch, window=0, up=1000.0 - 60)  # asked for while the server booted
    dmqueue.LAST.write_text(json.dumps({"t": 1000.0 - 5, "map": None}))  # already in its menu
    w.joined_at = 3
    assert w.run() == [0.0]


def test_no_link_while_the_server_sees_him_connecting(monkeypatch) -> None:
    w = World(monkeypatch)
    w.posts, w.joined_at = {10: None}, 45  # GSI says no map while the map loads
    w.console = {12: HANDSHAKE + CONNECT}
    assert w.run() == [11.0, 42.0]  # not every 8 s over the load; 30 s on, again


def test_bots_and_half_lines_do_not_hold_the_link(monkeypatch) -> None:
    w = World(monkeypatch)
    w.posts, w.joined_at = {10: None}, 24
    w.console = {12: "ClientPutInServer create new player controller [Squad]\n", 13: HANDSHAKE[:40]}
    assert w.run() == [11.0, 19.0]


def test_a_refused_connect_does_not_hold_the_link(monkeypatch) -> None:
    w = World(monkeypatch)
    w.posts, w.joined_at = {10: None}, 24
    w.console = {12: HANDSHAKE + "[Server] Rejecting connection: NETWORK_DISCONNECT_REJECT_BADPASSWORD\n"}
    assert w.run() == [11.0, 19.0]


def test_the_console_is_read_from_where_it_was_and_again_when_it_is_new(monkeypatch) -> None:
    World(monkeypatch)
    m = menujoin.Menu()
    assert not m.connecting()  # the line already there was an earlier join's
    peekserver.console_log().write_text("C2S_CONNECT\n")  # a new server's, shorter
    assert m.connecting()
    peekserver.console_log().unlink()
    m.held = 0.0
    assert not m.connecting() and not menujoin.Menu().connecting()


def test_posts_from_before_the_launch_say_nothing(monkeypatch) -> None:
    World(monkeypatch)
    dmqueue.LAST.write_text(json.dumps({"t": 990.0, "map": None}))
    m = menujoin.Menu()
    assert not m.at_menu() and not m.on_map()


def test_when_his_cs2_started(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cs2procs, "his", lambda: [str(os.getpid())])
    assert 0 <= menujoin.time.time() - STARTED_AT() < 3600  # this process, from the real /proc
    monkeypatch.setattr(cs2procs, "PROC", tmp_path)  # it died meanwhile
    assert STARTED_AT() is None
