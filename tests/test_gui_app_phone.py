"""The app's phone-sized video routes (coach.gui_app -> coach.phonevideo)."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest

from coach import gui_app, phonevideo


@pytest.fixture(autouse=True)
def _dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(phonevideo, "OUT", tmp_path / "phone")
    monkeypatch.setattr(gui_app.sessionreview, "REVIEWS", tmp_path / "rev")
    (tmp_path / "rev").mkdir()


def test_phone_video_route(tmp_path: Path) -> None:
    assert gui_app.route("/api/phonevideo/1")[0] == 404  # no such review
    mkv = tmp_path / "v.mkv"
    mkv.write_bytes(b"x")
    (tmp_path / "rev" / "1.json").write_text(json.dumps({"video": str(mkv)}))
    with mock.patch.object(phonevideo, "kick") as kick:
        code, body, _t, _h = gui_app.route("/api/phonevideo/1")
        assert (code, json.loads(body)) == (409, {"error": "preparing"})
        kick.assert_called_once()
    out = phonevideo.video_out("1")
    out.parent.mkdir(parents=True)
    out.write_bytes(b"small")
    assert gui_app.route("/api/phonevideo/1") == out


def test_phone_clip_route(tmp_path: Path) -> None:
    assert gui_app.route("/api/phoneclip/m/5")[0] == 404
    mkv = tmp_path / "5.mkv"
    mkv.write_bytes(b"x")
    with mock.patch.object(gui_app.roundclips, "clip_file", return_value=mkv), \
            mock.patch.object(phonevideo, "kick"):
        assert gui_app.route("/api/phoneclip/m/5")[0] == 409
        out = phonevideo.clip_out("m", "5")
        out.parent.mkdir(parents=True)
        out.write_bytes(b"small")
        assert gui_app.route("/api/phoneclip/m/5") == out
