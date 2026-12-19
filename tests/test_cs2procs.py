"""coach.cs2procs: the clip recorder's headless CS2 is never his game."""
from __future__ import annotations

import subprocess
from unittest import mock

from coach import cs2ctl, cs2procs


def fake_proc(tmp_path, monkeypatch, cmdlines: dict[str, bytes]) -> None:
    for pid, cmd in cmdlines.items():
        (tmp_path / pid).mkdir()
        (tmp_path / pid / "cmdline").write_bytes(cmd)
    monkeypatch.setattr(cs2procs, "PROC", tmp_path)
    monkeypatch.setattr(cs2procs.subprocess, "run",
                        lambda a, **k: subprocess.CompletedProcess(a, 0, stdout="\n".join([*cmdlines, "99"])))


HIS = b"/game/bin/linuxsteamrt64/cs2\0-steam\0+exec\0autoexec\0"
CLIP = b"/game/bin/linuxsteamrt64/cs2\0-steam\0-insecure\0+exec\0cs2coachclip\0"


def test_split_by_command_line(tmp_path, monkeypatch) -> None:
    fake_proc(tmp_path, monkeypatch, {"10": HIS, "11": CLIP, "12": b""})
    assert cs2procs.split() == (["10"], ["11"])  # 99 (gone) and 12 (a zombie, empty cmdline): neither
    assert cs2procs.his() == ["10"]
    assert cs2procs.clip() == ["11"]


def test_pgrep_args() -> None:
    with mock.patch.object(cs2procs.subprocess, "run", return_value=mock.Mock(stdout="1\n")) as run:
        assert cs2procs._pgrep() == ["1"]
    assert run.call_args.args[0] == ["pgrep", "-x", "cs2"]


def test_only_the_clip_cs2_is_no_game_of_his(tmp_path, monkeypatch) -> None:
    """The coordinator's case (2026-12-19): the clip instance playing a demo must not look like
    him in CS2, nor like his demo open (automatch), nor be the window cs2ctl presses keys in."""
    fake_proc(tmp_path, monkeypatch, {"11": CLIP})
    monkeypatch.setattr(cs2procs, "_pgrep", lambda: ["11"])
    assert not cs2ctl.cs2_running()
    assert cs2ctl._cs2_pid() is None
    assert not cs2ctl.demo_open()
