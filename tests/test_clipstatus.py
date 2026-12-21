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
    assert S.text("m1").startswith(f"Gave up after {R.MAX_TRIES} failed recordings")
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
