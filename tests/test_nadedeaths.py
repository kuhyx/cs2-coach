"""coach.nadedeaths: the new lineups where he dies in matches come first, up to half the new ones."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from coach import nadedeaths as D
from coach import nadeplan as P

UPPER = [-1648.9, 705.5, 31.8]   # his round path's entry into UpperTunnel (match 1797577730's demo)
LONG = [1250.9, 2068.8, 1.1]


def report(folder: Path, name: str, mp: str, deaths: dict, t: float, extra: dict | None = None) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / f"{name}.json"
    p.write_text(json.dumps({"map": mp, "death_places": deaths} | (extra or {})))
    os.utime(p, (t, t))


def paths(*pts: tuple[str, list[float]]) -> dict:
    return {"paths": [{"places": [[k, 0.0, 0, *xyz] for k, xyz in pts] + [["short"]]}, {}],
            "throws": [{"place": "LongA", "from": [*LONG, 90.0, 0.0]}, {"place": "MidDoors"}, {"place": "X", "from": [1.0]}]}


@pytest.fixture
def matches(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    f = tmp_path / "m"
    monkeypatch.setattr(D, "MATCHES", f)
    report(f, "old", "de_dust2", {"UpperTunnel": 9, "BDoors": 9}, 1.0)        # past the newest 3
    report(f, "m1", "de_dust2", {"UpperTunnel": 3, "LowerTunnel": 2}, 10.0, paths(("UpperTunnel", UPPER)))
    report(f, "m2", "de_dust2", {"UpperTunnel": 2, "LongA": 2, "Bad": "x"}, 20.0)
    report(f, "m3", "de_dust2", {"LongA": 2}, 30.0)
    report(f, "mirage", "de_mirage", {"LowerTunnel": 9}, 40.0)
    (f / "broken.json").write_text("{")
    (f / "list.json").write_text("[]")
    return f


def test_reports_and_places(matches: Path) -> None:
    ms = D.reports("de_dust2")
    assert len(ms) == 3 and "old" not in json.dumps(ms)
    assert D.places(ms) == {"UpperTunnel": 5, "LongA": 4}
    assert D.places(ms, 2) == {"UpperTunnel": 5, "LongA": 4, "LowerTunnel": 2}
    assert D.reports("de_dust2", matches, 1)[0]["death_places"] == {"LongA": 2}


def test_demo_time_orders_them(matches: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A demo's own time wins over its report's (reports are written again on each analysis)."""
    monkeypatch.setattr(D, "DEMOS", tmp_path / "demos")
    (tmp_path / "demos").mkdir()
    dem = tmp_path / "demos" / "old.dem"
    dem.write_text("")
    os.utime(dem, (50.0, 50.0))
    assert D.places(D.reports("de_dust2")) == {"UpperTunnel": 11, "BDoors": 9, "LongA": 4}   # m2, m3, old


def test_words() -> None:
    assert D.words("UpperTunnel") == {"upper", "tunnel"} <= D.words("Upper Tunnels Anti Push")
    assert D.words("LowerTunnel") <= D.words("Low Tunnels")
    assert D.words("LongA") <= D.words("Long A Anti-Push") and D.words("LongA") <= D.words("A Long")
    assert not D.words("LongA") <= D.words("CT Long Anti-Push")
    assert D.words("CTSpawn") == {"ct", "spawn"} and D.words("BombsiteB") == {"site", "b"}
    assert D.words("TopofMid") == {"top", "mid"} <= D.words("Top Mid") and D.words("Middle") == {"mid"}


def test_release() -> None:
    at = [("UpperTunnel", UPPER), ("LongA", LONG)]
    assert D.release([-1600.0, 800.0, 40.0], at) == "UpperTunnel"
    assert D.release([0.0, 0.0, 0.0], at) is None
    assert D.release([0.0, 0.0, 0.0], []) is None and D.release([], at) is None


def lineup(label: str, callout: str, pos: list[float], nade: str = "smokegrenade", side: str = "T") -> dict:
    return {"label": label, "source": "book", "map": "de_dust2", "difficulty": "medium", "side": side, "nade": nade,
            "callout": callout, "pos": pos, "land": [0.0, 0.0, 0.0], "how": "throw"}


def test_tags(matches: Path) -> None:
    book = [lineup("rush flash", "B Car Anti-Rush", [-1600.0, 760.0, 30.0], "flashbang"),
            lineup("anti push", "Upper Tunnels Anti Push", [-1400.0, 2400.0, 0.0], "flashbang", "CT"),
            lineup("long", "A Long", [0.0, 0.0, 0.0]),
            lineup("from long", "Xbox", [1260.0, 2060.0, 0.0]),
            lineup("mid", "Mid Doors", [0.0, 0.0, 0.0]), {"label": "no pos", "map": "de_dust2"}]
    assert D.tags(book) == {"rush flash": {"place": "Upper Tunnel", "n": 5}, "anti push": {"place": "Upper Tunnel", "n": 5},
                            "long": {"place": "Long A", "n": 4}, "from long": {"place": "Long A", "n": 4}}
    assert D.tags([]) == {} and D.tags([lineup("x", "Upper Tunnel", UPPER) | {"map": "de_nuke"}]) == {}


def test_plan_takes_up_to_half_the_new_ones_where_he_dies(matches: Path) -> None:
    """Review 1797577730: Upper Tunnel 5x, Long A 3x; the flash that opens Upper Tunnel came no sooner."""
    book = [lineup("a", "A Site", [0.0, 0.0, 0.0]), lineup("b", "B Site", [0.0, 0.0, 0.0]),
            lineup("c", "CT Spawn", [0.0, 0.0, 0.0]),
            lineup("long", "A Long", [0.0, 0.0, 0.0]),
            lineup("rush flash", "B Car Anti-Rush", [-1600.0, 760.0, 30.0], "flashbang"),
            lineup("jump", "Upper Tunnel", UPPER) | {"how": "jumpthrow"}]   # a locked technique waits
    got = P.plan(book, [], size=4, new=3)   # a map's first session: cap 1 of 3
    assert [(x["label"], x.get("died")) for x in got] == [("rush flash", {"place": "Upper Tunnel", "n": 5}),
                                                          ("a", None), ("b", None), ("c", None)]
    assert got[0]["callout"] == "Flash: B Car Anti-Rush"   # the call line as it is (the HUD budget)
    assert P.counts(got) == {"spots": 4, "going": 0, "new": 4, "review": 0, "died": 1}
    two = P.plan(book, [], size=4, new=4)   # cap 2: both, in the book's order
    assert [x["label"] for x in two] == ["long", "rush flash", "a", "b"]
    assert "died" not in P.counts(got[1:])
