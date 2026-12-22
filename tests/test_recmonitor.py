"""coach.recmonitor: the session video records the game monitor DP-1 only (review 1797840757)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from coach import recmonitor as rm

HIS = """Monitors: 2
 0: +*DP-1 3840/600x2160/340+0+0  DP-1
 1: +HDMI-1 2560/600x1440/340+3840+0  HDMI-1
"""
NO_DP = """Monitors: 2
 0: +HDMI-1 2560/600x1440/340+0+0  HDMI-1
 1: +*DP-2 1920/500x1080/300+2560+0  DP-2
"""


def test_monitors_parses_name_x_width_primary():
    assert rm.monitors(HIS) == [("DP-1", 0, 3840, True), ("HDMI-1", 3840, 2560, False)]
    assert rm.monitors("Can't open display\n") == []


def test_pick_is_the_game_monitor_wherever_cs2_is():
    assert rm.pick(HIS) == "DP-1"
    assert rm.pick(HIS, cs2_x=4000) == "DP-1"  # the coach's own window may be elsewhere: still DP-1


def test_pick_without_the_game_monitor():
    assert rm.pick(NO_DP, cs2_x=100) == "HDMI-1"   # where CS2's window is
    assert rm.pick(NO_DP, cs2_x=9000) == "DP-2"    # off every monitor: the primary
    assert rm.pick(NO_DP) == "DP-2"
    assert rm.pick(NO_DP.replace("*", "")) == "HDMI-1"  # no primary: the first
    assert rm.pick(HIS, game="HDMI-1") == "HDMI-1"
    assert rm.pick("") == rm.WHOLE                 # xrandr listed none: the whole screen


def _fake(monkeypatch, outs: dict):
    calls = []

    def run(cmd, **_):
        calls.append(cmd)
        out = outs.get(cmd[:2] if cmd[0] == "xdotool" else cmd[:1])
        if isinstance(out, BaseException):
            raise out
        return subprocess.CompletedProcess(cmd, 0, out or "", "")
    monkeypatch.setattr(rm.subprocess, "run", run)
    return calls


def test_main_takes_dp1_without_asking_for_cs2(monkeypatch):
    monkeypatch.delenv("CS2COACH_GAME_MONITOR", raising=False)
    calls = _fake(monkeypatch, {("xrandr",): HIS})
    assert rm.main() == "DP-1"
    assert [c[0] for c in calls] == ["xrandr"]


def test_main_falls_back_to_cs2s_window(monkeypatch):
    monkeypatch.setenv("CS2COACH_GAME_MONITOR", "DP-9")
    calls = _fake(monkeypatch, {("xrandr",): HIS, ("xdotool", "search"): "11\n22\n",
                                ("xdotool", "getwindowgeometry"): "WINDOW=22\nX=3840\nY=0\nWIDTH=2560\n"})
    assert rm.main() == "HDMI-1"
    assert ("xdotool", "search", "--onlyvisible", "--classname", "^cs2$") in calls  # not the coach's "cs2-coach"
    assert calls[-1][-1] == "22"


def test_cs2_x_none(monkeypatch):
    _fake(monkeypatch, {("xdotool", "search"): ""})
    assert rm.cs2_x() is None
    _fake(monkeypatch, {("xdotool", "search"): "5\n", ("xdotool", "getwindowgeometry"): "WINDOW=5\n"})
    assert rm.cs2_x() is None
    _fake(monkeypatch, {("xdotool", "search"): "5\n", ("xdotool", "getwindowgeometry"): "X=left\n"})
    assert rm.cs2_x() is None


def test_run_survives_a_missing_tool(monkeypatch):
    _fake(monkeypatch, {("xrandr",): OSError("no xrandr"), ("xdotool", "search"): subprocess.TimeoutExpired("x", 10)})
    assert rm.main() == rm.WHOLE
    assert rm.cs2_x() is None


def test_runs_as_a_plain_file_with_no_display(tmp_path):
    """The script runs it as a file with the system python3: no coach import, a name on stdout."""
    src = Path(rm.__file__)
    assert "from coach" not in src.read_text() and "import coach" not in src.read_text()
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "xrandr").write_text(f"#!/bin/sh\ncat <<'X'\n{HIS}X\n")
    (bin_ / "xrandr").chmod(0o755)
    out = subprocess.run([sys.executable, str(src)], capture_output=True, text=True, timeout=30, check=True,
                         env={"PATH": f"{bin_}:/usr/bin:/bin"}, cwd=tmp_path).stdout
    assert out == "DP-1\n"


def test_record_match_records_the_picked_monitor():
    sh = (Path(rm.__file__).parents[1] / "scripts" / "record_match.sh").read_text()
    assert 'coach/recmonitor.py"' in sh and 'gpu-screen-recorder -w "${mon:-screen}"' in sh
    assert "--class cs2" not in sh
