"""coach.sessionvideo: which video a session's review gets, and why it has no stills (review 1798651269);
coach.dmvideo's check of a Recoil Master session's video."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from unittest import mock

import pytest

from coach import dmhint, dmvideo, sessionvideo
from coach import sessionreview as S

T0 = time.mktime(time.strptime("2026-12-30_182109", "%Y-%m-%d_%H%M%S"))
REC = {"drill": "spray", "map": "recoil_master", "date": "2026-12-30", "started": T0, "ended": T0 + 848, "rows": []}


def mkv(folder: Path, name: str, written: float, size: int = 1) -> Path:
    folder.mkdir(exist_ok=True)
    f = folder / name
    f.write_bytes(b"x" * size)
    os.utime(f, (written, written))
    return f


def test_a_recorder_already_running_is_the_sessions_video(tmp_path: Path) -> None:
    d = tmp_path / "v"
    assert sessionvideo.find(REC, d) is None
    mkv(d, "2026-12-30_181228_strafe.mkv", T0 + 9999)  # not the last one started before it
    mkv(d, "notes.mkv", T0 + 848)
    f = mkv(d, "2026-12-30_181718_session.mkv", T0 + 848)
    assert sessionvideo.find(REC, d) == f
    assert sessionvideo.find(REC | {"drill": "match"}, d) is None  # it starts at its map
    os.utime(f, (T0 + 300, T0 + 300))
    assert sessionvideo.find(REC, d) is None  # stopped before the session's end
    os.utime(f, (T0 + 848, T0 + 848))
    own = mkv(d, "2026-12-30_182110_spray.mkv", T0 + 848)
    assert sessionvideo.find(REC, d) == own


def test_no_still_from_before_the_session() -> None:
    f, p = Path("2026-12-30_181718_session.mkv"), {"spread": True}
    assert sessionvideo.within(REC, f, p) == {"spread": True, "away": [(T0 - 231, T0)]}
    assert sessionvideo.within(REC, f, p | {"away": [(1, 2)]})["away"] == [(1, 2), (T0 - 231, T0)]
    assert sessionvideo.within(REC, Path("2026-12-30_182110_spray.mkv"), p) is p
    assert sessionvideo.within(REC, Path("v.mkv"), p) is p


@pytest.mark.parametrize(("video", "dur", "frames", "note"), [
    (None, None, [], "no video file"),
    ("2026-12-30_182110_spray.mkv", 847.0, [], "video has no stills"),
    ("2026-12-30_182110_spray.mkv", 847.0, [{"file": "f01.jpg", "t": 1.0}], None),
    ("2026-12-30_182110_spray.mkv", 4.0, [], "video rejected: 4 s of video for 14.0 min on the map")])
def test_the_review_says_why_there_are_no_stills(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, video: str | None,
                                                 dur: float | None, frames: list, note: str | None) -> None:
    monkeypatch.setattr(S, "VIDEOS", tmp_path / "v")
    monkeypatch.setattr(S, "INPUTS", tmp_path / "inputs")
    monkeypatch.setattr(S, "brief", lambda rec, firsts, stops: {})
    monkeypatch.setattr(S.reviewframes, "frames", lambda *a, **k: frames)
    monkeypatch.setattr(S.reviewframes, "duration", lambda f: dur)
    if video:
        mkv(tmp_path / "v", video, T0 + 848)
    with mock.patch.object(S, "ask", return_value={"summary": "ok"}) as ask:
        r = json.loads(S.review(REC | {"evidence": {"on_map_min": 14.0}}).read_text())
    assert r["video_note"] == note
    assert (f'"video_note": "{note}"' in ask.call_args[0][0]) == (note is not None)
    assert ("video_note" in ask.call_args[0][0]) == (note is not None)


def test_recoil_master_restarts_a_stuck_recorder_and_says_nothing() -> None:
    a, ev = {"drill": "spray", "map": "recoil_master", "started": T0}, {"on_map": True}
    old = "2026-12-30_181718_session.mkv"
    with mock.patch.object(dmvideo.video, "restart") as restart:
        assert dmhint.hint(a, {"on_map": False}, now=T0 + 5) is None
        assert dmhint.hint(a | {"stage": "score"}, ev, now=T0 + 5) is None
        assert not dmvideo.STATE.exists()  # looked at on the map alone
        mkv(dmvideo.VIDEOS, old, T0 + 10, 10)  # already running at the start: his video all the same
        assert dmhint.hint(a, ev, now=T0 + 10) is None
        mkv(dmvideo.VIDEOS, old, T0 + 70, 20)
        assert dmhint.hint(a, ev, now=T0 + 70) is None
        restart.assert_not_called()
        assert dmhint.hint(a, ev, now=T0 + 130) is None  # not grown: restarted, no words
        assert restart.call_count == 1
        mkv(dmvideo.VIDEOS, "2026-12-30_182320_spray.mkv", T0 + 190, 5)
        assert dmhint.hint(a, ev, now=T0 + 190) is None  # the new file
        assert restart.call_count == 1


def test_a_video_from_before_the_session_is_not_its_own() -> None:
    mkv(dmvideo.VIDEOS, "2026-12-30_181228_strafe.mkv", T0 - 230)
    assert dmvideo.newest(T0, "spray") is None
