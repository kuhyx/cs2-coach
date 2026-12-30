"""coach/dmempty.py: a click on an empty magazine is no shot; the score counts it, the strip says "EMPTY 0"."""
from __future__ import annotations

import gzip
import importlib.util
import json
from pathlib import Path

import pytest

from coach import dmempty, dmfollow, dmlast, dmlate, dmmaps, dmnokill, dmqueue, dmshots, inputs

SPEC = importlib.util.spec_from_file_location("dmstrip", Path(__file__).resolve().parent.parent / "tools" / "dmstrip.py")
dmstrip = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dmstrip)
AK, USP = "weapon_ak47", "weapon_usp_silencer"
WIN = [(100.0, 120.0)]
# he shoots at 2 s, runs it dry, clicks on nothing at 5 s (running) and 5.3 s, and after his reload at 5.6, 5.8 and 9 s
CLICKS = [2000, 5000, 5300, 5600, 5800, 9000]


def post(t: float, ammo: int | None = 30, **over) -> dict:
    return {"t": t, "me": True, "hp": 100, "gun": AK, "ammo": ammo} | over


POSTS = [post(100), post(102.1, 29), post(104, 0), post(105.1, None, gun=None), post(105.5, 30)]


@pytest.fixture
def logs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    monkeypatch.setattr(inputs, "no_shot_windows", list)
    lines = [(t, "b+") for t in CLICKS] + [(t + 50, "b-") for t in CLICKS]
    rows = [f"{t},{k},1,," for t, k in lines] + ["4000,k+,w,,", "5100,k-,w,,"]
    with gzip.open(p := tmp_path / "in.csv.gz", "wt") as f:
        f.write("# anchor unix=100.000 xtime=0\n" + "".join(r + "\n" for r in sorted(rows, key=lambda r: int(r.split(",")[0]))))
    return [p]


def first(logs: list[Path], posts: list[dict], wins: list = WIN, dead: list | None = None) -> tuple[dict, list[int]]:
    shots: list = []
    return dmshots.first(logs, wins, posts, shots, {}, {}, dead), [round(1000 * (t - 100)) for t, _ in shots]


def test_his_last_post_that_names_a_gun_says_it() -> None:
    live = dmlast.Live()
    for smp, empty in ((post(1, 0), True), (post(2, None, gun=None), True), (post(3, 20), False), (post(4, 0), True),
                       (post(5, None, gun="weapon_knife_t"), False), (post(6, 0), True), (post(7, 12, gun=USP), False),
                       (post(8, 0), True), (post(9, 0, hp=0), False), (post(10, 0), True), (post(11, 0, me=False), False),
                       ({"t": 12}, False), ({"t": 13, "me": True, "gun": AK}, False)):
        dmempty.see(live, smp)
        assert live.empty is empty, smp


def test_such_a_click_is_no_first_shot_and_the_next_bullet_is() -> None:
    live = dmlast.Live()
    live.context(AK, 100)
    dmempty.see(live, post(1, 0))
    assert dmempty.click(live, "b+", "1") and live.feed(5000, "b+", "1") is None
    assert not dmempty.click(live, "b-", "1") and not dmempty.click(live, "b+", "3")
    dmempty.see(live, post(2, 30))
    assert not dmempty.click(live, "b+", "1") and live.feed(5300, "b+", "1") == "0 still, 0/1"


def test_dead_or_on_the_scoreboard_it_is_not_one_of_these() -> None:
    live = dmlast.Live()
    live.empty = live.sim.dead = True  # dead with an empty rifle: a dead click (coach.dmdead)
    assert not dmempty.click(live, "b+", "1") and not live.idle()
    live.sim.dead, live.board.cursor = False, True
    assert not dmempty.click(live, "b+", "1") and live.idle()


def test_the_score_drops_and_counts_them(logs: list[Path]) -> None:
    got, shots = first(logs, POSTS)
    assert shots == [2000, 5600, 9000] and got["moving_pct"] == 0.0 and got["follow_ups"] == 1  # 5800
    assert (got["empty_clicks"], got["empty_t"]) == (2, [105000, 105300])
    was, shots = first(logs, [{k: v for k, v in p.items() if k != "ammo"} for p in POSTS])  # no ammo: as before
    assert shots == [2000, 5000, 9000] and was["moving_pct"] == 33.3 and was["follow_ups"] == 3
    assert "empty_clicks" not in was and "empty_t" not in was


def test_only_inside_the_windows_and_outside_a_no_shot_drill() -> None:
    assert dmempty.count([105000, 105300], [(100, 105.1)], []) == {"empty_clicks": 1, "empty_t": [105000]}
    assert dmempty.count([105000, 105300], WIN, [(104, 105.1)]) == {"empty_clicks": 1, "empty_t": [105300]}
    assert dmempty.count([105000], WIN, WIN) == dmempty.count([], WIN, []) == {}


def test_the_review_drops_the_same_clicks_from_the_record(logs: list[Path]) -> None:
    got, _ = first(logs, POSTS)
    rules = json.loads(json.dumps(dmfollow.keep(got)))
    rec = {"evidence": {"guns_t": [[100.0, AK]], "rules": rules}}
    assert dmshots.of(rec, logs, WIN) == got
    old = dmshots.of({"evidence": {"guns_t": [[100.0, AK]], "rules": {}}}, logs, WIN)  # recorded before this
    assert old["first_shots"] == 3 and old["moving_pct"] == 33.3 and "empty_clicks" not in old


def test_a_map_of_no_kill_keeps_the_sessions_count(logs: list[Path], monkeypatch: pytest.MonkeyPatch) -> None:
    got, _ = first(logs, POSTS)
    monkeypatch.setattr(dmmaps, "split", lambda samples, wins: [[(100.0, 104.0)], [(104.0, 120.0)]])
    left = dmnokill.first(got, [{"kills": 1}, {"kills": 0}], POSTS, WIN, logs)
    assert left["first_shots"] == 1 and (left["empty_clicks"], left["empty_t"]) == (2, [105000, 105300])


def test_the_review_line_gives_the_count() -> None:
    assert dmempty.line({"empty_clicks": 1}) == "; 1 click on an empty magazine, not counted"
    assert dmfollow.line({"empty_clicks": 3}) == "; 3 clicks on an empty magazine, not counted"
    assert dmfollow.line({"follow_ups": 9, "follow_moving_pct": 41.2, "empty_clicks": 3}) == \
        "; follow-up taps on the move 41.2 % (of 9, info); 3 clicks on an empty magazine, not counted"
    assert dmempty.line({}) == dmfollow.line({}) == "" and dmempty.keep({"first_shots": 3}) == {}


def test_the_strip_says_empty_until_the_next_first_shot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                         capsys: pytest.CaptureFixture) -> None:
    monkeypatch.setattr(dmqueue, "LAST", tmp_path / "last.json")
    wall, rung = [100.0], []
    monkeypatch.setattr(dmstrip.time, "time", lambda: wall[0])
    monkeypatch.setattr(dmstrip.dmwatch, "shot", lambda *a: None)
    monkeypatch.setattr(dmstrip.dmrun, "click", lambda live, started: rung.append(wall[0]))
    st: dict = {"on": True, "text": None, "seed": "Waiting for your first shots", "started": 1.0}
    live, watch = dmlast.Live(), dmlate.Watch()

    def his(ms: int, held: int = 50, **over) -> str:
        """A GSI post with `over`, then a click `ms` into the test: the strip's line after it."""
        wall[0] = 100 + ms / 1000
        dmqueue.note(post(wall[0] - 0.1, mode="deathmatch") | over)
        dmstrip.late(st, live, watch)
        live.context(over.get("gun", AK), over.get("hp", 100))
        dmstrip.heard(st, live, watch, (ms, "b+", "1"))
        wall[0] += held / 1000
        dmstrip.heard(st, live, watch, (ms + held, "b-", "1"))
        return dmstrip.line(st)

    assert his(1000, 1383) == "SPRAY 14"
    capsys.readouterr()
    assert his(3000, ammo=0) == "EMPTY 0" and rung == [101.0]  # over SPRAY, and no bell
    assert dmstrip.colour("EMPTY 0") == "#e0a030"
    assert "Click on an empty magazine: nothing fired, not counted" in capsys.readouterr().out
    assert his(3300, ammo=None, gun=None) == "EMPTY 0"  # his reload
    st |= {"warn": "BUY M4A1-S", "warn_gun": AK}
    assert dmstrip.line(st) == "BUY M4A1-S"
    st["warn"] = None
    with monkeypatch.context() as m:
        m.setattr(dmstrip.dmslump, "strip", lambda st: "SLUMP 5")
        assert dmstrip.line(st) == "SLUMP 5"
    assert his(3700) == "0 still, 0/2" and len(live.shots) == 2  # the next bullet: the shot line again
    assert his(5000, ammo=0) == "EMPTY 0"
    st["started"] = 2.0  # another session: its own line
    dmstrip.late(st, live, watch)
    assert dmstrip.line(st) == "Waiting for your first shots"


def test_off_the_map_or_outside_cs2_it_says_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    live = dmlast.Live()
    live.empty = True
    for state in ({"on": False}, {"on": True, "away": True}):
        st: dict = {"text": None, "seed": "Waiting"} | state
        dmstrip.heard(st, live, dmlate.Watch(), (1000, "b+", "1"))
        assert dmstrip.line(st) == "Waiting"
