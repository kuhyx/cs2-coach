"""Which map a drill session runs on: his matches' maps by weight, newer matches weigh more
(kuhy, 2026-12-17: "test ALL SPOTS FROM ALL GAMES so far, with more weight given most recent")."""
from __future__ import annotations

import pytest

from coach import launch, setups
from coach.launch import map_weights  # the real one (conftest swaps it out)


def test_newer_matches_weigh_more(monkeypatch: pytest.MonkeyPatch) -> None:
    ms = [{"map": "de_mirage", "demo": "003859820582019268647_1.dem"},
          {"map": "de_dust2", "demo": "match730_003859634483233816610_0_411.dem"},
          {"map": "de_dust2", "demo": "003859816624206905561_2.dem"}, {"map": None}]
    monkeypatch.setattr(setups, "load_matches", lambda: ms)
    w = map_weights()
    assert w["de_mirage"] == 1.0
    assert w["de_dust2"] == pytest.approx(0.7 + 0.49)


def test_no_demo_name_keeps_load_order(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(setups, "load_matches", lambda: [{"map": "de_dust2"}, {"map": "de_mirage"}])
    assert map_weights() == {"de_mirage": 1.0, "de_dust2": 0.7}


def test_sessions_follow_the_weights(monkeypatch: pytest.MonkeyPatch) -> None:
    sessions: list[dict] = []
    monkeypatch.setattr(launch, "map_weights", lambda: {"de_dust2": 2.0, "de_mirage": 1.0})
    monkeypatch.setattr(launch, "_sessions_of", lambda drill: sessions)
    maps = ["de_mirage", "de_dust2"]
    for _ in range(6):
        sessions.append({"map": launch._pick(maps, "strafe", "map")})
    got = [s["map"] for s in sessions]
    assert got[0] == "de_dust2"  # nothing played yet: the heavier map
    assert got.count("de_dust2") == 4 and got.count("de_mirage") == 2  # every game gets its share


def test_a_map_with_no_match_still_comes_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(launch, "map_weights", lambda: {"de_dust2": 1.0})
    monkeypatch.setattr(launch, "_sessions_of", lambda drill: [{"map": "de_dust2"}] * 11)
    assert launch._pick(["de_dust2", "de_nuke"], "strafe", "map") == "de_nuke"
