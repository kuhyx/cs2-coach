"""coach.clipyield: the clip recorder's CS2 out of Steam's way before his launch. Faked pids, a fake
Steam log and a fake os.kill: no real process is ever signalled. conftest fakes clear(); REAL is it."""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from unittest import mock

import pytest

from coach import clipyield as Y
from coach import cliplock, launch

REAL = Y.clear  # taken at import, before conftest's autouse fake


@pytest.fixture
def world(tmp_path, monkeypatch):
    """clip pids, the lock's job, Steam's log lines, and the signals sent."""
    w = {"clip": [], "job": None, "steam": [], "sent": [], "t": 0.0}
    proc = tmp_path / "proc"
    proc.mkdir()
    monkeypatch.setattr(cliplock, "PROC", proc)
    monkeypatch.setattr(Y.cs2procs, "clip", lambda: list(w["clip"]))
    monkeypatch.setattr(Y.cliplock, "holder", lambda: w["job"])
    (tmp_path / "steam" / "logs").mkdir(parents=True)
    monkeypatch.setattr(Y, "steam_root", lambda: tmp_path / "steam")

    def kill(pid: int, sig: int) -> None:
        w["sent"].append((pid, sig))
        if w.get("on_kill"):
            w["on_kill"](pid, sig)
    monkeypatch.setattr(Y.os, "kill", kill)

    def sleep(s: float) -> None:
        w["t"] += s
        if w.get("on_sleep"):
            w["on_sleep"]()
    monkeypatch.setattr(Y.time, "sleep", sleep)
    monkeypatch.setattr(Y.time, "monotonic", lambda: w["t"])
    w["proc"] = proc
    w["log"] = tmp_path / "steam" / "logs" / "console_log.txt"
    return w


def job(w, pid: int = 4242, cmd: bytes = b"/x/.venv/bin/python\0-m\0coach.roundclips\0") -> None:
    (w["proc"] / str(pid)).mkdir()
    (w["proc"] / str(pid) / "cmdline").write_bytes(cmd)
    w["job"] = pid


def steam(w, *events: str) -> None:
    w["log"].write_text("".join(f"[2026-12-19 21:29:4{i}] Game process {e} : AppID 730 \"\", ProcID 1\n"
                                for i, e in enumerate(events)))


def test_nothing_running_is_clear_at_once(world) -> None:
    assert REAL() is True
    assert world["sent"] == []


def test_the_job_is_asked_to_stop_and_its_cs2_goes(world) -> None:
    """The case of 2026-12-19: the recorder job and its CS2 up, Steam counting it."""
    job(world)
    world["clip"] = ["77"]
    steam(world, "added")

    def on_kill(pid: int, sig: int) -> None:  # roundclips' _term: its finally kills its CS2
        if sig == signal.SIGTERM:
            world["job"], world["clip"] = None, []
    world["on_kill"] = on_kill
    world["on_sleep"] = lambda: steam(world, "added", "removed") if world["t"] >= 1 else None
    assert REAL() is True
    assert world["sent"] == [(4242, signal.SIGTERM)]  # never a SIGKILL to anything
    assert world["t"] >= 1  # waited for Steam to drop it


def test_a_clip_cs2_with_no_job_is_killed(world) -> None:
    world["clip"] = ["77", "78"]
    world["on_kill"] = lambda pid, sig: world["clip"].remove(str(pid))
    assert REAL() is True
    assert world["sent"] == [(77, signal.SIGKILL), (78, signal.SIGKILL)]


def test_a_job_that_hangs_gets_its_cs2_killed_halfway_then_gives_up(world) -> None:
    job(world)
    world["clip"] = ["77"]
    assert REAL(wait=2) is False  # never went: the launch goes on anyway
    assert world["sent"][0] == (4242, signal.SIGTERM)
    assert world["sent"][1:] == [(77, signal.SIGKILL)]  # once, after half the wait
    assert world["t"] >= 2


def test_only_a_python_job_other_than_this_one_is_signalled(world) -> None:
    job(world, cmd=b"/usr/bin/cs2\0")  # a reused pid, not the recorder
    assert Y._job() is None
    world["job"] = os.getpid()
    assert Y._job() is None
    world["job"] = 999999999  # no /proc entry
    assert Y._job() is None


def test_signal_to_a_gone_pid_is_fine(world, monkeypatch) -> None:
    monkeypatch.setattr(Y.os, "kill", mock.Mock(side_effect=ProcessLookupError))
    Y._signal(1, signal.SIGKILL)


def test_steam_counts_its_last_line(world, monkeypatch) -> None:
    assert not Y.steam_counts_cs2()  # no log
    steam(world, "added")
    assert Y.steam_counts_cs2()
    steam(world, "added", "removed")
    assert not Y.steam_counts_cs2()
    world["log"].write_text("x" * (Y.TAIL + 10) + "Game process added : AppID 730 \"\"\n")
    assert Y.steam_counts_cs2()  # only the tail is read
    world["log"].write_text("Game process added : AppID 7300 \"\"\n")
    assert not Y.steam_counts_cs2()  # another app
    monkeypatch.setattr(Y, "steam_root", lambda: None)
    assert not Y.steam_counts_cs2()


def test_a_real_fake_process_is_found_and_killed(monkeypatch) -> None:
    """End to end on a real process: a sleeper started by this test with the clip mark on its command
    line (pgrep faked to it alone), never his game nor the recorder's real CS2."""
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", "+exec", "cs2coachclip"])
    try:
        mine = str(p.pid)
        monkeypatch.setattr(Y.cs2procs, "_pgrep", lambda: [mine])  # only ours, never another cs2
        monkeypatch.setattr(Y.cliplock, "holder", lambda: None)
        monkeypatch.setattr(Y, "steam_root", lambda: None)
        for _ in range(200):  # until it has exec'd (before that its cmdline is this test's)
            if Y.cs2procs.clip():
                break
            time.sleep(0.02)
        assert Y.cs2procs.clip() == [mine]
        assert REAL(wait=5) is True
        assert p.wait(timeout=5) == -signal.SIGKILL
    finally:
        if p.poll() is None:
            p.kill()


def test_launch_clears_before_every_applaunch(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(launch.clipyield, "clear", lambda: calls.append("clear") or True)
    monkeypatch.setattr(launch.subprocess, "Popen", lambda cmd, **k: calls.append(cmd))
    monkeypatch.setattr(launch.cs2ctl, "steam", lambda a: ["steam", *a])
    launch._applaunch(["-netconport", "1"])
    assert calls == ["clear", ["steam", "-applaunch", "730", "-netconport", "1"]]


def test_busy_names_the_drill_running(tmp_path, monkeypatch) -> None:
    assert launch.name("mollies") == "Molotov and HE lineups"
    assert launch.name("match") == "Premier match"
    assert launch.name("gone") == "gone"  # not in the plan
    monkeypatch.setattr("coach.gui_data.plan", mock.Mock(side_effect=OSError))
    assert launch.name("mollies") == "mollies"
    e = launch.busy("x")
    assert (e.code, e.detail) == ("busy", "x")


def test_one_start_refuses_with_the_start_in_flight(tmp_path) -> None:
    lock = tmp_path / "data" / "starting.lock"
    with launch.one_start(lock, "mollies"):
        assert lock.read_text() == "mollies"
        code = ("import sys; from pathlib import Path; from coach import launch\n"
                "try:\n    launch.one_start(Path(sys.argv[1]), 'smokes').__enter__()\n"
                "except launch.PracticeError as e:\n    print(e.code, e.detail)\n")
        out = subprocess.run([sys.executable, "-c", code, str(lock)], capture_output=True, text=True, timeout=30,
                             cwd=Path(launch.__file__).parents[1], check=True).stdout
        assert out.strip() == "busy Molotov and HE lineups"
    with launch.one_start(lock, "smokes"):  # free again: its own id now
        assert lock.read_text() == "smokes"
    lock.write_text("")
    with launch.one_start(lock, "x"), pytest.raises(launch.PracticeError) as e, launch.one_start(lock, "y"):
        pass
    assert e.value.detail == "x"
