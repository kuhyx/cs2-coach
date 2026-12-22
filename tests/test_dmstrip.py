"""tools/dmstrip.py: the DM moving-share strip's lines and its read-only poll of the coach."""
from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

from coach import dmstripstart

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
    assert dmstrip.sentence(live(last_shots=ls, rule="tap")) == "slid, 1/5"
    assert dmstrip.sentence(live(last_shots=ls, rule="hs")) == "stopped, 1/5"


def test_red_when_moving_green_when_stopped_at_bighud_size() -> None:
    assert dmstrip.colour("107 moving, 3/5") == dmstrip.colour("64 slid, 3/5") == dmstrip.colour("moving, 1/5") == "#ff4040"
    assert dmstrip.colour("0 stopped, 1/5") == dmstrip.colour("stopped, 0/1") == "#40e060"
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
    REAL_LAUNCH()
    cmd, kw = started[0]
    assert cmd[1].endswith("tools/dmstrip.py") and kw["env"]["DISPLAY"] and kw["start_new_session"]
    assert kw["stdout"].name == str(tmp_path / "dmstrip.log")  # his console: the strip's detail lines

    def boom(*a, **k):
        raise OSError("no python")
    monkeypatch.setattr(dmstripstart.subprocess, "Popen", boom)
    REAL_LAUNCH()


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
    assert st == {"seed": None, "on": False, "misses": 2, "rule": "hs"}  # the rule outlives a missed poll
