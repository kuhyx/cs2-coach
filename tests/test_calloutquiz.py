"""coach.calloutquiz: progress boxes, his-places-first order, the API routes and the answer action."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import calloutquiz as q
from coach import callouts, gamefacts, gui_app, gui_data, history, radar

POLY = [{"lower": False, "pts": [[0, 0], [10, 0], [10, 10]]}]
NAMES = {"de_dust2": [{"place": p, "name": n, "polys": POLY}
                      for p, n in [("ARamp", "A Ramp"), ("BDoors", "B Doors"), ("LongA", "Long A"), ("Pit", "Pit")]],
         "de_mirage": [{"place": "Jungle", "name": "Jungle", "polys": POLY}]}


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(radar, "RADAR", tmp_path / "radar")
    (tmp_path / "radar").mkdir()
    (tmp_path / "radar" / callouts.INDEX).write_text(json.dumps(NAMES))
    (tmp_path / "radar" / gamefacts.INDEX).write_text(json.dumps({"pl": {"Pit": "Dół"}}))
    monkeypatch.setattr(q, "PROGRESS", tmp_path / "data" / "callouts.json")
    monkeypatch.setattr(q, "MATCHES", tmp_path / "matches")
    monkeypatch.setattr(q, "_seen", {})
    (tmp_path / "matches").mkdir()
    (tmp_path / "matches" / "a.json").write_text(json.dumps({
        "map": "de_dust2", "death_places": {"Pit": 2, "LongA": "x"},
        "lost_duels": [{"me": {"place": "Pit"}, "enemy": {"place": "LongA"}}, {"me": {}}],
        "paths": [{"places": [["LongA", 0, 0, 1, 2, 3], []]}, {}]}))
    (tmp_path / "matches" / "b.json").write_text("{broken")
    history.HISTORY.write_text(json.dumps({"map": "de_mirage"}) + "\n" + json.dumps({"map": "de_mirage"}) + "\n")
    return tmp_path


def test_seen_counts_his_places(world: Path) -> None:
    assert q.seen() == {"de_dust2": {"Pit": 3, "LongA": 2}, "": {}}
    assert q.seen()["de_dust2"]["Pit"] == 3  # the second read comes from the cache
    assert q.played() == {"de_dust2": 1, "": 1, "de_mirage": 2}


def test_new_names_his_most_met_first(world: Path) -> None:
    got = q.quiz("de_dust2", now=1000)
    assert [p["place"] for p in got["places"]] == ["Pit", "LongA", "ARamp", "BDoors"]
    assert got["places"][0] | {"polys": None} == {"place": "Pit", "name": "Pit", "pl": "Dół", "polys": None, "box": 0,
                                                  "known": False, "seen": 3, "due": None, "right": 0, "wrong": 0}
    assert got["known_at"] == q.KNOWN
    assert q.quiz("de_nowhere") is None


def test_boxes_and_due_order(world: Path) -> None:
    t = 1000.0
    assert q.answer({"map": "de_dust2", "place": "BDoors", "right": True}, now=t) == {"box": 1, "due": t + 600, "right": 1}
    # right again before it is due: counted, no step up
    assert q.answer({"map": "de_dust2", "place": "BDoors", "right": True}, now=t + 5)["box"] == 1
    c = q.answer({"map": "de_dust2", "place": "BDoors", "right": True}, now=t + 700)
    assert (c["box"], c["due"], c["right"]) == (2, t + 700 + 86400, 3)
    miss = q.answer({"map": "de_dust2", "place": "ARamp", "right": False}, now=t)
    assert miss == {"box": 0, "due": t + q.MISS_S, "wrong": 1}
    order = [p["place"] for p in q.quiz("de_dust2", now=t + 400)["places"]]
    assert order == ["ARamp", "Pit", "LongA", "BDoors"]  # due, then new by his places, then later
    later = [p["place"] for p in q.quiz("de_dust2", now=t + 100)["places"]]
    assert later == ["Pit", "LongA", "ARamp", "BDoors"]  # nothing due yet: new first
    row = q.quiz("de_dust2", now=t)["places"][-1]
    assert (row["place"], row["known"], row["right"]) == ("BDoors", True, 3)
    q.PROGRESS.write_text(json.dumps({"de_dust2": {"Pit": {"box": 99, "due": 0}}}))
    c = q.answer({"map": "de_dust2", "place": "Pit", "right": True}, now=t)
    assert c["due"] == t + q.INTERVALS[-1]


def test_maps_known_due_and_played_first(world: Path) -> None:
    q.PROGRESS.parent.mkdir()
    q.PROGRESS.write_text(json.dumps({"de_dust2": {"LongA": {"box": 2, "due": 5000}, "Pit": {"box": -1, "due": 10},
                                                   "ARamp": "junk"}, "de_mirage": "junk"}))
    assert q.maps(now=1000) == [
        {"map": "de_mirage", "total": 1, "known": 0, "due": 0, "played": 2, "rev": "1-0-pl"},
        {"map": "de_dust2", "total": 4, "known": 1, "due": 1, "played": 1, "rev": "4-0-pl"}]
    assert q.answer({"map": "de_mirage", "place": "Jungle", "right": False}, now=1)["wrong"] == 1
    assert q.maps()[0]["due"] == 1


def test_bad_progress_file(world: Path) -> None:
    q.PROGRESS.parent.mkdir()
    q.PROGRESS.write_text("[]")
    assert q.load() == {}
    q.PROGRESS.write_text("{bad")
    assert q.load() == {}


@pytest.mark.parametrize("body", [{"map": "de_dust2", "place": "LongA"}, {"map": "Bad Map", "place": "x", "right": True},
                                  {"map": "de_dust2", "place": "Nowhere", "right": True}])
def test_answer_refuses(world: Path, body: dict) -> None:
    with pytest.raises(ValueError):
        q.answer(body)
    with pytest.raises(gui_data.BadRequest):
        gui_data.apply("callout", body)


def test_routes(world: Path) -> None:
    gui_data.apply("callout", {"map": "de_dust2", "place": "LongA", "right": True})
    assert json.loads(q.PROGRESS.read_text())["de_dust2"]["LongA"]["box"] == 1
    code, body, ctype, _ = gui_app.route("/api/callouts")
    assert (code, ctype) == (200, "application/json")
    assert [m["map"] for m in json.loads(body)["maps"]] == ["de_mirage", "de_dust2"]
    code, body, _, _ = gui_app.route("/api/callouts/de_dust2")
    assert code == 200 and json.loads(body)["map"] == "de_dust2"
    assert gui_app.route("/api/callouts/de_none")[0] == 404
    assert gui_app.route("/api/callouts/..%2F") is None
    assert q.route("/api/other") is None


def test_quiz_carries_what_the_phone_scores_by(world: Path) -> None:
    gui_data.apply("callout", {"map": "de_dust2", "place": "LongA", "right": True})
    got = q.quiz("de_dust2")
    assert (got["intervals"], got["miss_s"], got["rev"]) == (list(q.INTERVALS), q.MISS_S, "4-1-pl")
    due = {p["place"]: p["due"] for p in got["places"]}
    assert due["Pit"] is None and due["LongA"] > 0
    assert q.maps()[1]["rev"] == got["rev"]


def test_answer_given_offline_keeps_its_time_and_counts_once(world: Path) -> None:
    body = {"map": "de_dust2", "place": "Pit", "right": True, "at": 500, "uid": "a1"}
    first = q.answer(body, now=9000)
    assert (first["due"], first["uid"]) == (500 + q.INTERVALS[0], "a1")
    assert q.answer(body, now=9500) == first
    ahead = q.answer({"map": "de_dust2", "place": "BDoors", "right": False, "at": 99999, "uid": "a2"}, now=100)
    assert ahead["due"] == 100 + q.MISS_S
    flag = q.answer({"map": "de_dust2", "place": "ARamp", "right": False, "at": True}, now=100)
    assert flag["due"] == 100 + q.MISS_S
