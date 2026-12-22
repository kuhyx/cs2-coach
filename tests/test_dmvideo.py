"""coach.dmvideo: the DM session's video checked from its start, the strip's warning and the
recorder's restart (no real videos folder, no systemctl: conftest)."""
from __future__ import annotations

import time
from pathlib import Path
from unittest import mock

import pytest

from coach import dmhint, dmvideo, video

RESTART = video.restart  # the real one (conftest stubs it for every test)
T0 = time.mktime(time.strptime("2026-12-17_162302", "%Y-%m-%d_%H%M%S"))


def mkv(name: str, size: int) -> Path:
    dmvideo.VIDEOS.mkdir(parents=True, exist_ok=True)
    f = dmvideo.VIDEOS / name
    f.write_bytes(b"x" * size)
    return f


def test_the_newest_dm_video_of_the_session() -> None:
    assert dmvideo.newest(T0) is None  # no folder yet
    mkv("2026-12-17_162216_flow.mkv", 5)  # the flow before Rule DM: not his DM video
    mkv("2026-12-17_150000_dm.mkv", 5)  # an earlier session's
    mkv("notes_dm.mkv", 5)
    assert dmvideo.newest(T0) is None
    mkv("2026-12-17_162307_dm.mkv", 7)
    assert dmvideo.newest(T0) == ["2026-12-17_162307_dm.mkv", 7]
    mkv("2026-12-17_162500_dm.mkv", 3)  # a restart's
    assert dmvideo.newest(T0) == ["2026-12-17_162500_dm.mkv", 3]


def test_a_newest_file_gone_as_it_is_read() -> None:
    f = mkv("2026-12-17_162307_dm.mkv", 7)
    real = Path.stat

    def stat(p: Path, **kw):  # only the video is gone: glob stats the folder (Python 3.12's is_dir)
        if p == f:
            raise FileNotFoundError(p)
        return real(p, **kw)
    with mock.patch.object(Path, "stat", stat):
        assert dmvideo.newest(T0) is None


def test_growing_no_warning() -> None:
    f = mkv("2026-12-17_162307_dm.mkv", 10)
    with mock.patch.object(dmvideo.video, "restart") as restart:
        assert dmvideo.look(T0, T0 + 30) is None  # first on the map: noted
        f.write_bytes(b"x" * 20)
        assert dmvideo.look(T0, T0 + 60) is None  # not a minute yet
        assert dmvideo.look(T0, T0 + 90) is None  # grew
    restart.assert_not_called()


def test_stuck_warned_and_restarted_twice_then_warned_only() -> None:
    mkv("2026-12-17_162307_dm.mkv", 10)
    with mock.patch.object(dmvideo.video, "restart") as restart:
        assert dmvideo.look(T0, T0 + 30) is None
        assert dmvideo.look(T0, T0 + 90) == "Video not recording: restarted it"
        assert dmvideo.look(T0, T0 + 100) == "Video not recording: restarted it"  # held to the next look
        mkv("2026-12-17_162432_dm.mkv", 4)  # the restart's new file
        assert dmvideo.look(T0, T0 + 150) is None
        assert dmvideo.look(T0, T0 + 210) == "Video not recording: restarted it"
        assert dmvideo.look(T0, T0 + 270) == dmvideo.OFF  # out of restarts
        assert restart.call_count == dmvideo.RESTARTS


def test_no_file_at_all_and_an_empty_one() -> None:
    with mock.patch.object(dmvideo.video, "restart") as restart:
        assert dmvideo.look(T0, T0) is None
        assert dmvideo.look(T0, T0 + 60) == "Video not recording: restarted it"
        mkv("2026-12-17_162402_dm.mkv", 0)
        assert dmvideo.look(T0, T0 + 120) == "Video not recording: restarted it"  # a file, nothing in it
    assert restart.call_count == 2


def test_a_new_session_starts_over_and_a_broken_state_too() -> None:
    assert dmvideo.look(T0, T0) is None
    assert dmvideo.look(T0, T0 + 60) == "Video not recording: restarted it"
    assert dmvideo.look(T0 + 1000, T0 + 1001) is None  # another session: noted again
    dmvideo.STATE.write_text("[")
    assert dmvideo.look(T0, T0 + 1002) is None
    dmvideo.STATE.write_text("[1]")
    assert dmvideo.look(T0, T0 + 1003) is None


def test_on_the_strip_before_the_fault() -> None:
    a = {"drill": "dm", "started": T0}
    ev = {"seen_map": True, "rules": {"recent": {"n": 20, "moving_pct": 20.0, "counter_pct": 30.0, "fault": "ad", "fault_n": 4}}}
    assert dmhint.hint(a, ev, now=T0 + 10) == "Shooting mid-strafe 4/20"
    assert dmhint.hint(a, ev, now=T0 + 70) == "Video not recording: restarted it"  # one sentence, before the fault
    assert dmhint.hint(a, {"seen_map": True}, now=T0 + 110) == "Video not recording: restarted it"


def test_restart_is_the_units(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(video, "_systemctl", calls.append)
    RESTART()
    assert calls == ["restart"]
