"""coach.matchvideo and coach.videogaps (review 1797685834: a ▶ match's video held 25 min of his
other apps): the video starts at the map, a match never on its map keeps none, and the review's
frames skip the recorder's pauses (no real recorder, systemctl or ffmpeg)."""
from __future__ import annotations

import json
import os
import time
import unittest
from pathlib import Path
from unittest import mock

import pytest
import test_practice  # its fixtures; a module import, so its tests are not collected twice here
from test_sessionreview import ANSWER, REC, env  # noqa: F401  (the fixture)

from coach import matchvideo, peekserver, practice, recording, reviewframes, videogaps
from coach import sessionreview as S

A = {"drill": "match", "started": 1000.0, "stage": "run", "server": None}


def test_only_a_played_match_waits_for_its_map() -> None:
    assert matchvideo.waits(A)
    assert not matchvideo.waits(A | {"auto": True})  # his own match: never on video
    assert not matchvideo.waits(A | {"drill": "dm"})
    assert not matchvideo.waits(A | {"server": "peeks"})


def test_start_leaves_a_match_off_and_follow_starts_it_at_the_map(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(recording.video, "_systemctl", calls.append)
    recording.start(dict(A))
    assert calls == []  # at ▶: CS2's menu, maybe his other apps
    recording.start({"drill": "dm", "server": None})
    recording.start()  # no session given (coach.offline): as before
    assert calls == ["start", "start"]
    calls.clear()
    a = dict(A)
    assert not recording.follow(a, {"seen_map": False}) and not recording.follow(a) and calls == []
    assert recording.follow(a, {"seen_map": True}) and calls == ["start"] and a["video"]
    assert not recording.follow(a, {"seen_map": True}) and calls == ["start"]  # once


def test_unkept_deletes_a_match_video_off_its_map(tmp_path: Path) -> None:
    mkv, other = tmp_path / "2026-12-19_141034_match.mkv", tmp_path / "2026-12-19_141034_dm.mkv"
    for f in (mkv, other, videogaps.sidecar(mkv)):
        f.write_text("x")
    off = {"drill": "match", "evidence": {"seen_map": False}}
    assert matchvideo.unkept({"drill": "match", "evidence": {"seen_map": True}}, mkv) == (mkv, None)
    assert matchvideo.unkept({"drill": "dm", "evidence": {"seen_map": False}}, other) == (other, None)
    assert matchvideo.unkept({"drill": "match"}, mkv) == (mkv, None)  # no evidence: nothing known
    assert matchvideo.unkept(off, other) == (None, matchvideo.NOTE) and other.exists()  # not its own: left
    assert matchvideo.unkept(off, mkv) == (None, matchvideo.NOTE)
    assert not mkv.exists() and not videogaps.sidecar(mkv).exists()
    assert matchvideo.unkept(off, None) == (None, matchvideo.NOTE)


def test_review_of_a_match_off_its_map_gets_only_the_evidence(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    mkv = env / "2026-12-15_200000_match.mkv"
    mkv.write_text("x")
    monkeypatch.setattr(S, "find_video", lambda rec: mkv)
    monkeypatch.setattr(S.reviewframes, "duration", lambda v: pytest.fail("no video to measure"))
    monkeypatch.setattr(S.reviewframes, "frames", lambda *a, **k: pytest.fail("no frames"))
    with mock.patch.object(S, "ask", return_value=json.loads(json.dumps(ANSWER))) as ask:
        f = S.review(REC | {"drill": "match", "evidence": {"seen_map": False}})
    r = json.loads(f.read_text())
    assert (r["video"], r["video_s"], r["video_note"]) == (None, None, matchvideo.NOTE) and not mkv.exists()
    assert '"video_note": "no match: video not kept"' in ask.call_args[0][0] and '"frames": []' in ask.call_args[0][0]


def test_gaps_read_from_the_pauses_file(tmp_path: Path) -> None:
    mkv = tmp_path / "v_match.mkv"
    assert videogaps.read(mkv) == []
    videogaps.sidecar(mkv).write_text("100.5 pause\n120 resume\nbad\n130 resume\n200 pause\n200.5 pause\n")
    assert videogaps.read(mkv) == [(100.5, 120.0)]  # an open pause and no video: no end
    mkv.write_text("x")
    os.utime(mkv, (260.0, 260.0))
    assert videogaps.read(mkv) == [(100.5, 120.0), (200.0, 260.0)]  # open: to its last write
    assert videogaps.total(videogaps.read(mkv)) == 79.5


def test_video_seconds_skip_the_pauses() -> None:
    gaps = [(110.0, 130.0), (150.0, 160.0)]
    assert [videogaps.video_t(u, 100.0, gaps) for u in (105, 115, 140, 155, 170)] == [5, 10, 20, 30, 40]
    assert [videogaps.unix(t, 100.0, gaps) for t in (5, 20, 40)] == [105, 140, 170]
    assert videogaps.paused(115, gaps) and not videogaps.paused(110, gaps) and not videogaps.paused(140, gaps)
    assert videogaps.video_t(115, 100.0) == 15 and videogaps.unix(15, 100.0) == 115  # no pauses


def test_frames_land_past_a_pause(tmp_path: Path) -> None:
    stamp = time.mktime(time.strptime("2026-12-19_141034", "%Y-%m-%d_%H%M%S"))
    start = stamp + 0.6
    mkv = tmp_path / "2026-12-19_141034_match.mkv"
    mkv.write_text("x")
    os.utime(mkv, (start + 400, start + 400))  # 300 s of video, 100 s paused
    videogaps.sidecar(mkv).write_text(f"{start + 100} pause\n{start + 200} resume\n")
    assert reviewframes.video_start(mkv, 300.0) == pytest.approx(start)
    seeks: list[float] = []
    with mock.patch.object(reviewframes, "grab", side_effect=lambda m, t, f: seeks.append(t) or True):
        shots = reviewframes.frames(mkv, tmp_path / "f", 300.0, [(start + 50.2, "counter"), (start + 150, "counter"),
                                                                  (start + 250.2, "counter")], n=2, spread=False)
    assert seeks == [50.2, 150.2]  # the shot in the pause has no frame; the one after it 100 s earlier
    assert reviewframes.shot(start + 250.2, start, [(start + 250.2, "counter")], {}, None, None, None,
                             gaps=videogaps.read(mkv))["t"] == 150.2
    assert reviewframes.pick([], start, 300.0, n=1, gaps=videogaps.read(mkv))[0]["u"] == pytest.approx(start + 250)
    assert [s["u"] for s in shots] == [round(start + 50.2, 2), round(start + 250.2, 2)]


class TickTest(unittest.TestCase):
    """Through coach.practice: a ▶ match's video starts on the first tick that saw its map."""

    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)
        p = mock.patch.object(peekserver, "stop", lambda force=False: None)
        p.start()
        self.addCleanup(p.stop)

    def test_the_first_tick_on_its_map_starts_it(self) -> None:
        a = practice.start("match")
        self.assertEqual(self.video, [])  # at ▶: off
        with mock.patch.object(practice, "evidence", lambda a, now=None: {"seen_map": False}), \
                mock.patch.object(practice, "_credit", lambda a, ev: None), \
                mock.patch.object(practice.plugclock, "write", lambda a, ev, now: None), \
                mock.patch.object(practice.matchfocus, "close", lambda a, ev: True):
            practice._tick()
            self.assertEqual(self.video, [])
            practice.evidence = lambda a, now=None: {"seen_map": True}  # restored by the patch above
            practice._tick()
            practice._tick()
        self.assertEqual(self.video, ["start"])  # once
        self.assertGreaterEqual(practice._load_active()["video"], a["started"])
