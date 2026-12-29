"""coach.gamefacts and coach.phonelineups: the phone drills' data and their routes."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import callouts, gamefacts as gf, gui_app, nadedrill, nadeplan, phonelineups, radar

GUN = """\tweapon_{} =
\t{{
\t\tm_nPrice = {}
\t\tm_nKillAward = 300
\t\tm_nDamage = 36
\t\tm_flArmorRatio = 1.55
\t\tm_flRangeModifier = 0.98
\t\tm_flHeadshotMultiplier = 4.0
\t\tm_nNumBullets = 1
{}\t}}
"""
VDATA = (GUN.format("ak47", 2700, "\t\tm_flMaxSpeed = [ 215.0, 215.0 ]\n") + GUN.format("awp", 4750, "")
         + GUN.format("taser", 200, "") + "\tweapon_smokegrenade =\n\t{\n\t\tm_nPrice = 300\n\t}\n")
ITEMS = '"name"\t"item_kevlar"\n{\n"in game price"\t"650"\n}\n"name"\t"item_defuser"\n{\n"in game price"\t"400"\n}\n'
POLISH = '"SFUI_x" "y"\n"Pit"\t"Dół"\n'
CFG = "cash_team_loser_bonus 1400 // each\nmp_startmoney\t800\nsv_cheats 0\n"


@pytest.fixture
def server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    csgo = tmp_path / "csgo"
    (csgo / "cfg").mkdir(parents=True)
    (csgo / "cfg" / "gamemode_competitive.cfg").write_text(CFG)
    monkeypatch.setattr(radar, "RADAR", tmp_path / "radar")
    (tmp_path / "radar").mkdir()
    (tmp_path / "radar" / callouts.INDEX).write_text(json.dumps({"de_dust2": [{"place": "Pit", "name": "Pit"}]}))
    monkeypatch.setattr(radar, "vpk", lambda: csgo / "pak01_dir.vpk")

    def run(*args: object) -> str:
        name, out = str(args[3]).removesuffix("_c"), Path(str(args[5]))
        f = out / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text({gf.VDATA: VDATA, gf.ITEMS: ITEMS, gf.POLISH: POLISH}[name])
        return ""
    monkeypatch.setattr(callouts, "_run", run)
    monkeypatch.setattr(callouts, "display", lambda place, loc: "Dół")
    return csgo


def test_the_games_own_numbers(server: Path) -> None:
    assert gf.main([]) == 1  # no server yet
    assert gf.load() == {"guns": [], "items": {}, "cash": {}, "pl": {}}
    (server / "pak01_dir.vpk").write_bytes(b"vpk")
    assert gf.main(["--force"]) == 0
    d = gf.load()
    assert [(g["id"], g["price"], g["speed"]) for g in d["guns"]] == [("ak47", 2700, 215), ("awp", 4750, 250)]
    assert d["items"] == {"smokegrenade": 300, "kevlar": 650, "kit": 400}
    assert d["cash"] == {"team_loser_bonus": 1400, "startmoney": 800}
    assert d["pl"] == {"Pit": "Dół"}
    assert json.loads(gui_app.route("/api/gamefacts")[1]) == d


def test_read_again_only_when_the_game_changed(server: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (server / "pak01_dir.vpk").write_bytes(b"vpk")
    assert gf.extract()

    def boom(*a: object) -> str:
        raise OSError("no VRF")
    monkeypatch.setattr(callouts, "_run", boom)
    assert gf.extract()  # up to date: nothing run
    assert not gf.extract(force=True)
    assert len(gf.load()["guns"]) == 2  # the old file stays


def test_the_nade_book_on_the_radar(monkeypatch: pytest.MonkeyPatch) -> None:
    e = {"id": "a", "side": "CT", "nade": "incgrenade", "name": "Ramp Molotov", "how": "jumpthrow", "move": "standing",
         "click": "left", "pos": [0, 0, 0], "ang": [0, 0], "land": [100, -200, -50]}
    book = {"de_nuke": [e, e | {"id": "b", "name": "Hut Molotov", "callout": "Hut"}, e | {"id": "c", "land": None}],
            "de_none": [e]}
    monkeypatch.setattr(radar, "overviews", lambda: {"de_nuke": {"pos_x": -500, "pos_y": 500, "scale": 2, "lower_below": -40}})
    monkeypatch.setattr(nadedrill, "load_book", lambda: book)
    hut = nadedrill.book_spot("de_nuke", book["de_nuke"][1])["label"]
    monkeypatch.setattr(nadeplan, "past_rows", lambda mp: [{"label": hut}, {"label": hut}])
    got = json.loads(gui_app.route("/api/lineups")[1])["maps"]
    assert list(got) == ["de_nuke"] and [r["id"] for r in got["de_nuke"]] == ["b", "a"]  # thrown before: first
    assert got["de_nuke"][0] == {
        "id": "b", "nade": "molotov", "side": "CT", "name": "Hut Molotov", "callout": "Hut", "thrown": 2,
        "how": nadedrill.how_text(e), "pos": [250, 250], "pos_lower": False, "land": [300, 350], "land_lower": True}
    assert got["de_nuke"][1]["callout"] == "Ramp Molotov"
