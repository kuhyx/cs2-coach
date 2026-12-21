"""Why a round's clip is missing, and recording it now (coach.clipstatus; kuhy, 2026-12-21)."""
import json
import time
from unittest import mock

import pytest

from coach import clipstatus as S
from coach import roundclips as R


@pytest.fixture
def match(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "MATCHES", tmp_path / "m")
    monkeypatch.setattr(R, "DEMOS", tmp_path / "d")
    for d in (R.MATCHES, R.DEMOS):
        d.mkdir()
    (R.MATCHES / "m1.json").write_text("{}")
    (R.DEMOS / "m1.dem").write_text("x")
    return "m1"


def test_text_says_no_demo_gave_up_or_waiting():
    assert "demo is not on disk" in S.text("m1", False)
    assert "No attempt" in S.text("m1") and "next background pass" in S.text("m1")
    S.note_pass("stepped aside, his CS2 is running")
    S.note("m1", "no clips, Gone: no nested display in 150 s")
    txt = S.text("m1")
    assert "Last pass" in txt and "his CS2 is running" in txt and "no nested display" in txt
    R._bump("m1", R.MAX_TRIES)
    assert S.text("m1").startswith(f"Failed {R.MAX_TRIES} times in a row, trying again about ")
    assert S._when(time.time() - 3 * 86400)[0].isalpha()  # another day: with its date


def test_a_bad_file_reads_as_nothing():
    R.WORK.mkdir(parents=True)
    (R.WORK / "attempts.json").write_text("[1]")
    assert S._read("attempts.json") == {} and S._read("none.json") == {}


def test_record_now_forgives_the_fails_and_starts_a_pass(match):
    R._bump(match, R.MAX_TRIES)
    with mock.patch.object(S.subprocess, "run") as run, mock.patch("coach.clipwait.refuse", return_value=""):
        assert S.record_now(match) == "started"
    assert R._fails().get(match) is None and S.priority() == match
    assert run.call_args.args[0][-1] == S.UNIT
    S.clear_priority()
    assert S.priority() is None


def test_record_now_says_why_not(match, monkeypatch):
    with pytest.raises(S.Refused, match="no such match"):
        S.record_now("../x")
    (R.DEMOS / "m1.dem").unlink()
    with pytest.raises(S.Refused, match="demo"):
        S.record_now(match)
    (R.DEMOS / "m1.dem").write_text("x")
    with mock.patch("coach.clipwait.refuse", return_value="his CS2 is running"), \
            pytest.raises(S.Refused, match="his CS2 is running"):
        S.record_now(match)
    with mock.patch("coach.clipwait.refuse", return_value=""), \
            mock.patch("coach.cliplock.recording", return_value=True), \
            pytest.raises(S.Refused, match="already running"):
        S.record_now(match)
    assert json.loads(json.dumps(S._read("now.json"))) == {}


def test_the_clip_now_action_starts_it_or_says_why_not():
    from coach import gui_data as G  # noqa: PLC0415
    with mock.patch.object(S, "record_now", return_value="started") as now:
        G.apply("clip_now", {"match": "m1"})
    now.assert_called_once_with("m1")
    with mock.patch.object(S, "record_now", side_effect=S.Refused("not now, his CS2 is running")), \
            pytest.raises(G.BadRequest, match="his CS2 is running"):
        G.apply("clip_now", {"match": "m1"})


def test_a_benched_match_is_tried_again_after_hours_not_never(match):
    """2026-12-20 03:55: three "no nested display" launches in one night benched a match for good."""
    assert S.rested("m1")  # no attempt on record (the fails date from before attempts were kept)
    R._bump("m1", R.MAX_TRIES)
    R.MATCHES.joinpath("m1.json").write_text(json.dumps({"flagged_rounds": [{"tick": 7}]}))
    assert [m["id"] for m in R.wanted()] == ["m1"]
    S.note("m1", "no clips, Gone: no nested display in 150 s")
    assert not S.rested("m1") and R.wanted() == []
    assert "trying again about" in S.text("m1")
    S._write("attempts.json", {"m1": {"at": time.time() - S.RETRY_S - 1, "result": "no clips"}})
    assert S.rested("m1") and [m["id"] for m in R.wanted()] == ["m1"]
    assert "at the next background pass" in S.text("m1")


def test_the_tracker_shows_each_step_to_the_round_and_a_dead_job_shows_none():
    assert S.progress("m1") is None
    t = S.Tracker(["m1", "m2"], 5, "Starting")
    t.finished = 0
    with mock.patch("coach.cliplock.holder", return_value=None):
        assert S.progress("m1") is None  # its job is gone: no bar that never moves
    with mock.patch("coach.cliplock.holder", return_value=t_pid()):
        t.say("Recording clip 1 of 2", True)
        assert S.progress("m2") == {"label": "Recording clip 1 of 2", "done": 1, "total": 5, "since": t.at}
        assert S.progress("other") is None
        t.at = 0
        t.beat("same step, 3 s")  # a wait counts its seconds
        assert S.progress("m1")["label"] == "same step, 3 s" and S.progress("m1")["done"] == 1
        t.end("2 of 2 clips recorded")
        assert S.progress("m1") is None and S._read("progress.json")["done"] == 5


def t_pid():
    import os
    return os.getpid()


def test_record_now_shows_queued_at_once_refuses_a_second_click_and_a_stale_queue_lapses(match):
    with mock.patch.object(S.subprocess, "run"), mock.patch("coach.clipwait.refuse", return_value=""):
        S.record_now(match)
        assert S.progress(match)["label"].startswith("Waiting for the recorder")
        with pytest.raises(S.Refused, match="already running"):
            S.record_now(match)
        d = S._read("progress.json")
        S._write("progress.json", d | {"at": time.time() - S.QUEUED_S - 1})  # the service never took it
        assert S.progress(match) is None
        assert S.record_now(match) == "started"
    S.end_pass("Not now, his CS2 is running")
    assert S.progress(match) is None and S._read("progress.json")["state"] == "ended"


def test_the_round_in_the_state_shows_how_far_its_recording_is(match):
    from coach import gui_data as G  # noqa: PLC0415
    R.MATCHES.joinpath("m1.json").write_text(json.dumps({"flagged_rounds": [{"tick": 7}]}))
    with mock.patch.object(G, "DEMOS", R.DEMOS), mock.patch.object(G, "MATCHES", R.MATCHES), \
            mock.patch.object(G.roundguide, "guide", return_value=None), \
            mock.patch.object(G.roundrepeat, "mark"), mock.patch.object(G, "plan", return_value={}), \
            mock.patch.object(G, "load_tracker", return_value={"settings": {}, "sessions": [], "ratings": []}), \
            mock.patch.object(G, "_jsons", side_effect=lambda d: [{"_id": "m1", "_mtime": 1, "flagged_rounds": [{"tick": 7}]}] if d == R.MATCHES else []), \
            mock.patch.object(G, "INPUT_REPORTS", R.MATCHES), \
            mock.patch.object(G.practice, "live", return_value=None), mock.patch.object(G.sessionreview, "load", return_value=[]), \
            mock.patch.object(G.history, "resumable", return_value=[]), mock.patch.object(G.history, "played", return_value={}), \
            mock.patch.object(G.lockdays, "days", return_value=[]), mock.patch.object(G.changes, "state", return_value={}), \
            mock.patch("coach.clipstatus.progress", return_value={"label": "Recording clip 1 of 1", "done": 2, "total": 5, "since": 1.0}):
        f = G.state()["matches"][0]["flagged_rounds"][0]
    assert (f["clip_progress"]["done"], f["clip_progress"]["total"]) == (2, 5)
