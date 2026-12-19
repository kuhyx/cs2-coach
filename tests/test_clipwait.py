"""coach.clipwait: when the clip recorder steps aside (a drill start) and waits (a busy machine)."""
from __future__ import annotations

from pathlib import Path

import pytest

from coach import clipwait, practice
from coach.clipio import Yield
from tests.test_roundclips import World, w  # noqa: F401 - w is the fixture


def lock(tmp: Path, held: bool) -> None:
    data = tmp / "data"
    data.mkdir(exist_ok=True)
    (data / "starting.lock").write_text("")
    ino = (data / "starting.lock").stat().st_ino
    (tmp / "locks").write_text(f"1: FLOCK  ADVISORY  WRITE 99 08:02:{ino if held else 1} 0 EOF\n2: POSIX  ADVISORY  READ 5 00:1a:77 0 EOF\n")


def test_a_drill_start_is_its_held_lock_or_a_coach_launch_process(w: World, tmp_path: Path) -> None:  # noqa: F811
    assert not clipwait.starting() and clipwait.refuse() == ""  # no lock file, no locks table
    lock(tmp_path, False)
    assert not clipwait.starting()
    lock(tmp_path, True)
    assert clipwait.starting() and clipwait.refuse() == "a drill is starting"
    lock(tmp_path, False)
    (w.proc / "12").mkdir(parents=True)
    (w.proc / "12" / "cmdline").write_bytes(b"python\0-m\0coach.gui\0")
    (w.proc / "13").mkdir()  # no cmdline: gone
    (w.proc / "self").mkdir()  # not a pid
    assert not clipwait.starting()
    (w.proc / "12" / "cmdline").write_bytes(b"python\0-m\0coach.launch\0--join\0peeks\0")
    assert clipwait.starting()


def test_refuse_names_what_he_does(w: World, tmp_path: Path) -> None:  # noqa: F811
    w.his = ["5"]
    assert clipwait.refuse() == "his CS2 is running"
    w.his = []
    practice.ACTIVE.write_text("{}")
    assert clipwait.refuse() == "a drill session is active"


def stat(w: World, idle: int, total: int) -> None:
    w.proc.mkdir(exist_ok=True)
    (w.proc / "stat").write_text(f"cpu  {total - idle} 0 0 {idle} 0 0 0 0\ncpu0 1 2 3 4 5\n")


def test_busy_is_the_share_of_cpu_not_idle_over_the_span(w: World) -> None:  # noqa: F811
    assert clipwait.busy(w.io) == 0.0  # no /proc/stat
    stat(w, 0, 0)
    assert clipwait.busy(w.io) == 0.0  # no time passed
    (w.proc / "stat").write_text("cpu  a b\n")
    assert clipwait.busy(w.io) == 0.0
    stat(w, 100, 400)
    io, base = w.io, w.sleep
    io.sleep = lambda s: (base(s), stat(w, 100 + 300, 400 + 400))[0]  # 300 of the next 400 ticks idle
    assert clipwait.busy(io, 1.0) == pytest.approx(0.25)


def test_calm_waits_for_a_quiet_machine_then_goes_on_anyway(w: World) -> None:  # noqa: F811
    n, base, say, idle = [0, 0], w.sleep, [], [0.1]

    def sleep(s):  # each sleep is 100 ticks of the CPUs, `idle[0]` of them idle
        base(s)
        n[0] += 1
        n[1] += int(100 * idle[0])
        stat(w, n[1], n[0] * 100)

    w.io.sleep = sleep
    stat(w, 0, 0)
    sleeps = []
    w.io.sleep = lambda s: (sleeps.append(s), sleep(s), idle.__setitem__(0, 0.9 if n[0] > 7 else 0.1))[0]
    clipwait.calm(w.io, say.append)
    assert say == [] and clipwait.CALM_POLL in sleeps and 15 < w.t < 200  # busy for a few polls, then quiet
    idle[0], t = 0.0, w.t
    w.io.sleep = lambda s: (sleeps.append(s), sleep(s))[0]  # never quiet
    clipwait.calm(w.io, say.append)
    assert say == ["clips: the machine stayed busy, recording anyway"] and clipwait.CALM_WAIT <= w.t - t < clipwait.CALM_WAIT + 40
    w.his = ["5"]
    with pytest.raises(Yield, match="his CS2 is running"):
        clipwait.calm(w.io, say.append)


def test_the_recorder_yields_the_moment_a_drill_starts(w: World, tmp_path: Path) -> None:  # noqa: F811
    from coach import roundclips as R
    lock(tmp_path, True)
    job = R.Job(w.io, w.cs2)
    with pytest.raises(Yield, match="a drill is starting"):
        job.check()
