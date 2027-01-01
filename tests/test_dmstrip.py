"""tools/dmstrip.py: the DM moving-share strip's lines and its read-only poll of the coach."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import time
from pathlib import Path

from coach import cs2ctl, dmstripstart

SPEC = importlib.util.spec_from_file_location("dmstrip", Path(__file__).resolve().parent.parent / "tools" / "dmstrip.py")
dmstrip = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dmstrip)


def live(**rules) -> dict:
    return {"drill": "dm", "evidence": {"rules": rules}}


def test_sentence_for_a_dm_session() -> None:
    assert dmstrip.sentence(None) is None and dmstrip.sentence({"drill": "flow"}) is None
    assert dmstrip.sentence(live()) == "Waiting for your first shots"
    ls = {"n": 5, "moving_pct": 40.0, "last": {"class": "moving", "key": "ad", "ms": None}}
    assert dmstrip.sentence(live(last_shots=ls)) == "moving, 2/5"
    ls = {"n": 5, "moving_pct": 20.0, "last": {"class": "release", "key": None, "ms": 90}}
    assert dmstrip.sentence(live(last_shots=ls, rule="tap")) == "let go, 1/5"
    assert dmstrip.sentence(live(last_shots=ls, rule="hs")) == "stopped, 1/5"
    for c in ("counter", "still"):
        ls["last"]["class"] = c
        assert dmstrip.sentence(live(last_shots=ls, rule="tap")) == f"{c}, 1/5"


def test_red_when_moving_green_only_when_counter_strafed_at_bighud_size() -> None:
    assert dmstrip.colour("107 moving, 3/5") == dmstrip.colour("0 let go, 0/1") == dmstrip.colour("let go, 1/5") == dmstrip.colour("moving, 1/5") == "#ff4040"
    assert dmstrip.colour("83 early, 2/5") == "#ff4040"
    assert dmstrip.colour("0 counter, 1/5") == dmstrip.colour("counter, 0/1") == "#40e060"
    assert dmstrip.colour("0 still, 1/5") == dmstrip.colour("still, 0/1") == "#ffffff"
    assert dmstrip.colour("9 stopped, 1/5") == "#ffffff"  # a let-go stop rule "hs" counts
    assert dmstrip.colour("Waiting for your first shots") == dmstrip.colour("") == "#e0a030"
    assert dmstrip.FONT_PT == 72 and dmstrip.Y_FRAC == 0.74  # his placement stays


def test_poll_reads_the_coach_and_survives_its_failures(monkeypatch) -> None:
    def run(out):
        return lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=out)
    monkeypatch.setattr(dmstrip.subprocess, "run", run(json.dumps({"drill": "dm"})))
    assert dmstrip.poll() == {"drill": "dm"}
    monkeypatch.setattr(dmstrip.subprocess, "run", run("[]"))
    assert dmstrip.poll() is None
    monkeypatch.setattr(dmstrip.subprocess, "run", run("not json"))
    assert dmstrip.poll() is None


REAL_LAUNCH = dmstripstart.launch  # before the conftest's no-op


def test_a_dm_start_gets_the_strip_and_no_other_drill_does(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(dmstripstart, "launch", lambda: calls.append(1))
    assert dmstripstart.after({"drill": "flow"}) == {"drill": "flow"} and not calls
    assert dmstripstart.after({"drill": "dm"}) == {"drill": "dm"} and calls == [1]


def test_launch_runs_the_strip_detached_and_never_fails_the_start(monkeypatch, tmp_path) -> None:
    started = []
    monkeypatch.setattr(dmstripstart, "LOG", tmp_path / "dmstrip.log")
    monkeypatch.setattr(dmstripstart.subprocess, "Popen", lambda cmd, **kw: started.append((cmd, kw)))
    monkeypatch.setattr(dmstripstart.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(dmstripstart, "display", lambda: {"XAUTHORITY": "/now"})
    REAL_LAUNCH()
    cmd, kw = started[0]
    scope = len(cs2ctl.OWN_SCOPE)  # out of the coach's cgroup: its restart must not kill the strip
    assert started[0][1]["env"]["XAUTHORITY"] == "/now"
    assert cmd[:scope] == cs2ctl.OWN_SCOPE and cmd[scope] == dmstripstart.PYTHON
    assert cmd[-1].endswith("tools/dmstrip.py") and kw["env"]["DISPLAY"] and kw["start_new_session"]
    assert kw["stdout"].name == str(tmp_path / "dmstrip.log")  # his console: the strip's detail lines

    monkeypatch.setattr(dmstripstart.shutil, "which", lambda name: None)  # no systemd-run: a plain child
    REAL_LAUNCH()
    assert started[1][0][0] == dmstripstart.PYTHON

    def boom(*a, **k):
        raise OSError("no python")
    monkeypatch.setattr(dmstripstart.subprocess, "Popen", boom)
    REAL_LAUNCH()


def test_a_coach_that_starts_gives_a_running_dm_session_its_strip_back(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(dmstripstart, "launch", lambda: calls.append(1))
    a = {"drill": "dm", "stage": "run", "started": time.time() - 100}
    for gone in (None, a | {"drill": "flow"}, a | {"stage": "score"}, a | {"started": time.time() - 700}):
        dmstripstart.resume(gone, 600)
    assert not calls
    dmstripstart.resume(a, 600)
    assert calls == [1]


def test_gate_and_follow(monkeypatch) -> None:
    import threading
    assert not dmstrip.gate(None) and not dmstrip.gate({"drill": "flow"}) and not dmstrip.gate(live())
    assert dmstrip.gate({"drill": "dm", "evidence": {"on_map": True}})
    stop, st = threading.Event(), {"misses": 0}
    polls = iter([{"drill": "dm", "evidence": {"on_map": True, "rules": {"rule": "hs"}}}, None])

    def poll():
        try:
            return next(polls)
        except StopIteration:
            stop.set()
            return None
    monkeypatch.setattr(dmstrip, "poll", poll)
    monkeypatch.setattr(dmstrip, "POLL_MS", 0)
    dmstrip.follow(st, stop)
    assert st == {"seed": None, "on": False, "misses": 2, "rule": "hs", "warn": None, "warn_gun": None, "started": None, "cue": None}  # the rule outlives a missed poll


AK, M4, USP = "weapon_ak47", "weapon_m4a1_silencer", "weapon_usp_silencer"


def on_map(rules: dict, **kw) -> dict:
    return {"drill": "dm", "evidence": {"on_map": True, "rules": rules}} | kw


def test_the_wrong_gun_outranks_the_shot_line_until_it_changes() -> None:
    r = {"guns": [AK, M4, USP], "gun": M4, "in_hand": {"gun": AK, "since": 100.0}}
    assert dmstrip.alarm(on_map(r), 103.5) == ("BUY M4A1-S", AK)
    assert dmstrip.alarm(on_map(r), 102.0) == (None, None)  # not 3 s yet
    assert dmstrip.alarm(on_map(r | {"in_hand": {"gun": M4, "since": 100.0}}), 110.0) == (None, None)  # his gun
    assert dmstrip.alarm(on_map(r, stage="score"), 110.0) == (None, None)  # over: the score's own lines
    assert dmstrip.alarm(live(**r), 110.0) == (None, None) and dmstrip.alarm(None, 110.0) == (None, None)  # off the map
    st = {"warn": "BUY M4A1-S", "warn_gun": AK, "gun": AK, "text": "107 moving, 3/5", "seed": "moving, 3/5"}
    assert dmstrip.line(st) == "BUY M4A1-S" and dmstrip.line(st | {"gun": None}) == "BUY M4A1-S"
    assert dmstrip.line(st | {"gun": M4}) == "107 moving, 3/5"  # bought his gun: before the next poll
    assert dmstrip.line(st | {"warn": None}) == "107 moving, 3/5" and dmstrip.line({"seed": "moving, 3/5"}) == "moving, 3/5"
    assert dmstrip.colour("BUY M4A1-S") == dmstrip.colour("BUY AK/M4A1-S") == "#ff4040"


def test_on_a_new_map_of_the_session_the_lock_carries_over(tmp_path, monkeypatch, capsys) -> None:
    """Map 1 on T with his AK, map 2 on CT: the AK he holds there is not that side's gun (36 AK kills scored 0)."""
    import threading
    from unittest import mock
    from coach import dmdrill
    (tmp_path / "dm.json").write_text(json.dumps({"guns": [AK, M4, USP], "rule": "tap"}))

    def s(t, kills, gun, team, phase="live"):
        return {"t": t, "map": "de_dust2", "mode": "deathmatch", "phase": phase, "me": True, "kills": kills, "rhs": 0,
                "gun": gun, "team": team, "hp": 100}
    t_map = [s(0, 0, "weapon_glock", "T"), s(10, 3, AK, "T"), s(100, 6, AK, "T"), s(105, None, None, None, "gameover")]
    ct_map = [s(110, 0, USP, "CT"), s(112, 0, AK, "CT"), s(120, 0, AK, "CT")]
    with mock.patch.object(dmdrill.dmshots, "first", return_value={"first_shots": 20, "moving_pct": 10.0}):
        rules = dmdrill.judge({"mode": "deathmatch"}, t_map + ct_map, [], [], [(0, 100), (110, 200)], 120.0, tmp_path, tmp_path)["rules"]
    assert rules["in_hand"] == {"gun": AK, "since": 112} and rules["gun"] == M4
    stop, st = threading.Event(), {"misses": 0, "warn": None}
    polls = iter([on_map(rules), on_map(rules)])

    def poll():
        if (p := next(polls, None)) is None:
            stop.set()
        return p
    monkeypatch.setattr(dmstrip, "poll", poll)
    monkeypatch.setattr(dmstrip, "POLL_MS", 0)
    monkeypatch.setattr(dmstrip.time, "time", lambda: 120.0)
    dmstrip.follow(st, stop)
    assert capsys.readouterr().out.count("Buy M4A1-S") == 1  # his console, once as it came on
    assert (st["warn"], st["warn_gun"]) == (None, None)  # the last poll found no session
    st["warn"], st["warn_gun"] = dmstrip.alarm(on_map(rules), 120.0)
    assert dmstrip.line(st | {"gun": AK, "text": "0 stopped, 1/5"}) == "BUY M4A1-S"


def test_hidden_and_kept_while_cs2_is_not_in_front(monkeypatch) -> None:
    import threading
    notes, front = [], [False]
    monkeypatch.setattr(dmstrip.dmaway, "front", lambda: front[0])
    monkeypatch.setattr(dmstrip.dmaway, "note", lambda started, there, now: notes.append((started, there)))
    st: dict = {}
    dmstrip.look(st)
    assert st["away"] and notes == []  # no session yet: hidden, nothing kept
    st["started"], stop = 1000.0, threading.Event()
    front[0] = True
    monkeypatch.setattr(dmstrip, "FRONT_S", 0)
    monkeypatch.setattr(stop, "wait", lambda s: stop.set())
    dmstrip.looks(st, stop)
    assert not st["away"] and notes == [(1000.0, True)]

    calls: list[str] = []

    class Win:
        def __getattr__(self, name):
            return lambda: calls.append(name)
    assert dmstrip.hide(Win(), False, False) is False and not calls
    assert dmstrip.hide(Win(), True, False) and dmstrip.hide(Win(), True, True) and calls == ["withdraw"]
    assert dmstrip.hide(Win(), False, True) is False and calls == ["withdraw", "deiconify", "lift"]


def test_follow_keeps_the_running_sessions_start(monkeypatch) -> None:
    import threading
    stop, st = threading.Event(), {"misses": 0}

    def poll():
        stop.set()
        return {"drill": "dm", "started": 7.0, "evidence": {"rules": {}}}
    monkeypatch.setattr(dmstrip, "poll", poll)
    monkeypatch.setattr(dmstrip, "POLL_MS", 0)
    dmstrip.follow(st, stop)
    assert st["started"] == 7.0
