"""coach/dmspray.py: "SPRAY 14" on the DM strip."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from coach import dmbursts, dmlast, dmlate, dmqueue, dmrun, dmspray

SPEC = importlib.util.spec_from_file_location("dmstrip", Path(__file__).resolve().parent.parent / "tools" / "dmstrip.py")
dmstrip = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dmstrip)


def post(t: float, **over) -> dict:
    return {"t": t, "me": True, "hp": 100, "gun": "weapon_ak47", "ammo": 30} | over


def hold(ms: int, *posts: dict, key: tuple | None = None) -> int | None:
    """The bullets shown for a press at unix 100 held `ms`, after / during which `posts` came."""
    h = dmspray.Hold()
    for p in posts or (post(99),):
        h.post(p)
        h.post(p)  # the same post read again
    assert h.key((5000, "b+", "1"), 100.0) is None
    if key:
        assert h.key((5000 + key[0], "k+", key[1]), 100.0) is None
    return h.key((5000 + ms, "b-", "1"), 100 + ms / 1000)


def test_a_spray_is_what_the_score_calls_one() -> None:
    assert hold(499) is None and hold(500) == 6 and hold(1383) == 14
    for gun in ("weapon_usp_silencer", "weapon_knife_t", "weapon_hegrenade", "weapon_healthshot"):
        assert hold(900, post(99, gun=gun)) is None
    assert hold(900, post(99, hp=0)) is None and hold(900, post(99, me=False)) is None  # dead at the press
    assert dmbursts.spray("weapon_ak47", 500) and not dmbursts.spray("weapon_glock", 900)


def test_an_unknown_gun_shows_nothing_and_a_post_with_none_keeps_it() -> None:
    assert hold(900, post(99, gun=None)) is None
    assert hold(900, post(101)) is None  # no post before the press
    assert hold(900, post(98), post(99, gun=None, ammo=None)) == 10
    assert hold(900, post(99, ammo=None)) == 10
    assert hold(900, post(100.0, gun="weapon_usp_silencer")) is None  # read late, older than the press


def test_no_more_bullets_than_the_magazine_held() -> None:
    assert hold(4000) == 30 and hold(4000, post(99, ammo=7)) == 7 and hold(900, post(99, ammo=0)) is None
    assert hold(2000, key=(900, "r")) == 10  # reload: the hold goes on, the bullets do not
    assert hold(2000, key=(900, "w")) == 21


def test_death_or_another_gun_in_the_hold_ends_the_count() -> None:
    assert hold(2000, post(99), post(100.9, hp=0)) == 10
    assert hold(2000, post(99), post(100.9, me=False, gun="weapon_awp")) == 10
    assert hold(2000, post(99), post(100.9, gun="weapon_usp_silencer")) == 10
    assert hold(2000, post(99), post(100.9, ammo=20)) == 21  # same gun: still firing


def test_a_release_or_key_without_a_press() -> None:
    h = dmspray.Hold()
    assert h.key((1, "b-", "1"), 1.0) is None and h.key((2, "k+", "r"), 1.0) is None and h.reload is None


def test_the_strip_reads_spray_until_the_next_first_shot(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(dmqueue, "LAST", tmp_path / "last_gsi.json")
    wall = [100.0]
    monkeypatch.setattr(dmstrip.time, "time", lambda: wall[0])
    monkeypatch.setattr(dmstrip.dmwatch, "shot", lambda *a: None)
    monkeypatch.setattr(dmspray.dmwarn, "_play", lambda s: None)
    st: dict = {"misses": 0, "on": True, "seed": "Waiting for your first shots"}
    live, watch = dmlast.Live(), dmlate.Watch()

    def click(ms: int, held: int) -> None:
        wall[0] = 100 + ms / 1000
        dmstrip.heard(st, live, watch, (ms, "b+", "1"))
        wall[0] += held / 1000
        dmstrip.heard(st, live, watch, (ms + held, "b-", "1"))

    click(1000, 900)  # no post yet: the gun is unknown
    assert dmstrip.line(st).endswith("0/1")
    dmqueue.note(post(99, mode="deathmatch"))
    dmstrip.late(st, live, watch)
    click(3000, 1383)
    assert dmstrip.line(st) == "SPRAY 14" and dmstrip.colour("SPRAY 14") == dmstrip.COLOURS["moving"]
    click(6000, 90)
    assert dmstrip.line(st).endswith("0/3")  # the next first shot: the shot line again
    click(9000, 600)
    st |= {"warn": "BUY M4A1-S", "warn_gun": "weapon_ak47"}
    assert dmstrip.line(st) == "BUY M4A1-S"
    st["warn"] = None
    monkeypatch.setattr(dmstrip.dmslump, "strip", lambda st: "SLUMP 5")
    assert dmstrip.line(st) == "SLUMP 5"


def test_off_the_map_a_hold_is_dropped() -> None:
    st: dict = {"on": True}
    dmspray.see(st, post(99))
    dmspray.heard(st, (1000, "b+", "1"), 100)
    st["on"] = False
    dmspray.heard(st, (2000, "b-", "1"), 101)
    st["on"] = True
    dmspray.heard(st, (9000, "b-", "1"), 108)
    assert dmspray.strip(st) is None


def test_a_new_session_does_not_bring_the_old_spray_back() -> None:
    st: dict = {"on": True, "session": 1}
    dmspray.see(st, post(99))
    dmspray.heard(st, (1000, "b+", "1"), 100)
    dmspray.heard(st, (1900, "b-", "1"), 100.9)
    assert dmspray.strip(st) == "SPRAY 10"
    st["session"] = 2  # "shot_at" goes with the old session
    assert dmspray.strip(st) is None


def open_hold(*posts: dict, key: tuple | None = None, **st_over) -> tuple[dict, list]:
    """A strip state with mouse1 down since unix 100, and the sounds it played."""
    st: dict = {"on": True, "started": 1} | st_over
    for p in posts or (post(99),):
        dmspray.see(st, p)
    dmspray.heard(st, (5000, "b+", "1"), 100.0)
    if key:
        dmspray.heard(st, (5000 + key[0], "k+", key[1]), 100.0)
    return st, []


def test_spray_comes_at_the_6th_bullet_with_one_sound_a_hold(monkeypatch) -> None:
    st, played = open_hold()
    monkeypatch.setattr(dmspray.dmwarn, "_play", played.append)
    dmspray.held(st, 100.49)
    assert dmspray.strip(st) is None and not played
    dmspray.held(st, 100.53)
    dmspray.held(st, 100.9)
    assert dmspray.strip(st) == "SPRAY 6" and played == [dmspray.SOUND] and dmspray.SOUND != dmrun.SHOT
    dmspray.heard(st, (6383, "b-", "1"), 101.383)
    assert dmspray.strip(st) == "SPRAY 14"
    dmspray.held(st, 102.0)  # no button down
    dmspray.heard(st, (9000, "b+", "1"), 104.0)
    dmspray.held(st, 104.6)
    assert played == [dmspray.SOUND] * 2


def test_no_early_spray_without_a_6th_bullet_or_in_a_scored_session(monkeypatch) -> None:
    played: list = []
    monkeypatch.setattr(dmspray.dmwarn, "_play", played.append)
    for st, _ in (open_hold(post(99, gun="weapon_usp_silencer")), open_hold(post(99, ammo=0)),
                  open_hold(post(99), post(100.3, hp=0)), open_hold(post(99), post(100.3, gun="weapon_knife_t")),
                  open_hold(key=(300, "r"))):
        dmspray.held(st, 100.6)
        assert dmspray.strip(st) is None
    for st, _ in (open_hold(away=True), open_hold()):
        st["on"] = bool(st.get("away"))  # out of CS2, or off the map
        dmspray.held(st, 100.6)
        st |= {"on": True, "away": False}
        dmspray.held(st, 100.7)
        assert dmspray.strip(st) is None
    dmspray.held({"on": True}, 100.6)  # no post yet
    assert not played
    st, _ = open_hold(started=None)
    dmspray.held(st, 100.6)
    assert dmspray.strip(st) == "SPRAY 6" and not played


def test_a_release_the_key_log_times_under_the_6th_bullet_takes_it_back(monkeypatch) -> None:
    monkeypatch.setattr(dmspray.dmwarn, "_play", lambda s: None)
    st, _ = open_hold()
    dmspray.held(st, 100.51)
    dmspray.heard(st, (5480, "b-", "1"), 100.52)
    assert dmspray.strip(st) is None


def test_the_posts_loop_looks_at_the_open_hold(monkeypatch) -> None:
    stop, seen = dmstrip.threading.Event(), []
    monkeypatch.setattr(dmstrip, "late", lambda *a: None)
    monkeypatch.setattr(dmstrip.dmspray, "held", lambda st, now: seen.append(st) or stop.set())
    dmstrip.posts({}, None, None, dmstrip.threading.Lock(), stop)
    assert seen == [{}]
