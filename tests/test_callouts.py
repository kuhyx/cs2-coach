"""coach.callouts: the place entities, their hulls on the radar, names and the CLI (VRF faked)."""
from __future__ import annotations

import io
import json
import os
import struct
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from coach import callouts, radar

DUST = {"pos_x": -2476.0, "pos_y": 3239.0, "scale": 4.4}
NUKE = {"pos_x": -3453.0, "pos_y": 2887.0, "scale": 7.0, "lower_below": -495.0}
BOX = [(x, y, z) for x in (-8.0, 8.0) for y in (-8.0, 8.0) for z in (-8.0, 8.0)]


def ent(place: str, model: str, origin: str = "0.0, 0.0, 0.0", extra: str = "") -> str:
    return (f'place_name                     "{place}"\nclassname                      "env_cs_place"\n'
            f"origin                         [ {origin} ]\n{extra}"
            f'model                          resource_name:"maps/de_x/entities/{model}.vmdl"\n')


def hexes(pts: list[tuple[float, float, float]]) -> str:
    raw = b"".join(struct.pack("<3f", *p) for p in pts)
    return " ".join(f"{b:02X}" for b in raw)


def phys(models: dict[str, list[list[tuple[float, float, float]]]]) -> str:
    out = []
    for i, (stem, hulls) in enumerate(models.items(), 1):
        out.append(f"[{i}/{len(models)}] /tmp/x/maps/de_x/entities/{stem}.vmdl_c\n\tResource Type: Model\n")
        for h in hulls:
            out.append(f"\t\t\t\t\t\tm_VertexPositions = \n\t\t\t\t\t\t#[\n\t\t\t\t\t\t\t{hexes(h)}\n\t\t\t\t\t\t]\n")
    return "".join(out)


VENTS = "\n".join([
    "====0====\nclassname                      \"worldspawn\"\n",
    "====1====\n" + ent("LongA", "m1", "1000.0, 2000.0, 0.0"),
    "====2====\n" + ent("LongA", "m2", "1100.0, 2000.0, 0.0", "angles [ 0.0, 90.0, 0.0 ]\nscales [ 2.0, 1.0, 1.0 ]\n"),
    "====3====\n" + ent("", "m1"),
    "====4====\nplace_name \"NoModel\"\nclassname \"env_cs_place\"\n",
    "====5====\n" + ent("TopofMid", "m3", "bad, 1"),
])


def test_parse_places() -> None:
    p = callouts.parse_places(VENTS)
    assert [e["place"] for e in p] == ["LongA", "LongA", "TopofMid"]
    assert p[0] == {"place": "LongA", "origin": (1000.0, 2000.0, 0.0), "yaw": 0.0, "scale": (1.0, 1.0, 1.0), "model": "m1"}
    assert (p[1]["yaw"], p[1]["scale"]) == (90.0, (2.0, 1.0, 1.0))
    assert p[2]["origin"] == (0.0, 0.0, 0.0)  # an unreadable origin


def test_parse_hulls() -> None:
    text = phys({"m1": [BOX, BOX[:2]], "m2": [BOX], "empty": []}) + "\t\tm_spheres = [  ]\n"
    h = callouts.parse_hulls(text)
    assert set(h) == {"m1", "m2"} and len(h["m1"]) == 1  # under 3 points is no hull
    assert h["m1"][0][0] == (-8.0, -8.0, -8.0)


def test_convex() -> None:
    pts = [(0, 0), (2, 0), (2, 2), (0, 2), (1, 1), (1, 0)]
    assert callouts.convex(pts) == [(0, 0), (2, 0), (2, 2), (0, 2)]
    assert callouts.convex([(0, 0), (0, 0), (1, 1)]) == [(0, 0), (1, 1)]


def test_polygons_rotate_scale_and_floors() -> None:
    places = callouts.parse_places(VENTS)
    hulls = {"m1": [BOX], "m2": [BOX], "m3": [[(0, 0, 0), (1, 0, 0), (2, 0, 0)]]}
    p = callouts.polygons(places, hulls, DUST)
    assert set(p) == {"LongA"}  # TopofMid's hull is a line
    a, b = p["LongA"]
    assert a == {"lower": False, "pts": [[788.2, 279.8], [791.8, 279.8], [791.8, 283.4], [788.2, 283.4]]}
    xs = [x for x, _ in b["pts"]]
    assert round(max(xs) - min(xs), 1) == 3.6  # turned 90°: the doubled x runs along y
    deep = [{"place": "Hell", "origin": (0.0, 0.0, -600.0), "yaw": 0.0, "scale": (1.0, 1.0, 1.0), "model": "m1"}]
    assert callouts.polygons(deep, hulls, NUKE)["Hell"][0]["lower"] is True
    assert callouts.polygons(deep, hulls, DUST)["Hell"][0]["lower"] is False


def test_names() -> None:
    loc = callouts.parse_loc('"lang"\n{\n "Tokens"\n {\n\t\t"TopofMid"\t\t"Top of Mid"\n\t\t"topofmid" "x"\n }\n}\n')
    assert loc["topofmid"] == "Top of Mid"
    assert callouts.display("TopofMid", loc) == "Top of Mid"
    assert callouts.display("BackAlley", {}) == "Back Alley"
    assert callouts.display("CTSpawn", {}) == "CT Spawn"
    got = callouts.build(callouts.parse_places(VENTS), {"m1": [BOX]}, DUST, {"longa": "Long A"})
    assert [(e["place"], e["name"], len(e["polys"])) for e in got] == [("LongA", "Long A", 1)]


def test_variant() -> None:
    names = {"de_ancient", "de_ancient_night", "de_dust2"}
    assert callouts.variant("de_ancient_night", names)
    assert not callouts.variant("de_ancient", names)


@pytest.fixture
def server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(radar, "RADAR", tmp_path / "radar")
    monkeypatch.setenv("CS2COACH_SERVER_HOME", str(tmp_path / "home"))
    csgo = tmp_path / "home" / "cs2-server" / "game" / "csgo"
    (csgo / "maps").mkdir(parents=True)
    (tmp_path / "radar").mkdir()
    (tmp_path / "radar" / "overviews.json").write_text(json.dumps(
        {"de_dust2": DUST, "de_nuke": NUKE, "de_dust2_night": DUST, "de_cbble": DUST, "ar_x": DUST}))
    for m in ("de_dust2", "de_nuke", "de_dust2_night", "ar_x"):
        (csgo / "maps" / f"{m}.vpk").write_bytes(b"vpk")
    return csgo


def fake_vrf(fail: set[str], few: set[str], broken: str = "de_nuke"):
    """A Source2Viewer-CLI that writes what each call of read_map and read_loc wants."""
    four = "\n".join(f"===={i}====\n" + ent(n, "m1", f"{i * 100}.0, 0.0, 0.0") for i, n in enumerate("ABCD"))

    def run(cmd: list[str], **kw: object) -> subprocess.CompletedProcess:
        args = dict(zip(cmd[1::2], cmd[2::2]))
        src, out = Path(args["-i"]), Path(args.get("-o", "."))
        if src.name in {f"{m}.vpk" for m in fail}:
            raise subprocess.CalledProcessError(1, cmd)
        if src.name == "pak01_dir.vpk":
            (out / "resource").mkdir(parents=True)
            (out / callouts.LOC).write_text('"Tokens"\n{\n "A" "Alpha"\n}\n')
        elif src.suffix == ".vpk":
            name = src.stem
            (out / "maps" / name / "entities").mkdir(parents=True)
            (out / "maps" / name / "entities" / "default_ents.vents_c").write_bytes(b"x")
        elif src.name == "default_ents.vents_c":
            name = src.parent.parent.name
            if name != broken:
                out.mkdir(parents=True)
                (out / "default_ents.vents").write_text(four if name not in few else VENTS)
        else:
            return subprocess.CompletedProcess(cmd, 0, stdout=phys({"m1": [BOX]}))
        return subprocess.CompletedProcess(cmd, 0, stdout="")
    return run


def test_extract_and_cli(server: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(radar, "vrf", lambda: Path("/vrf"))
    monkeypatch.setattr(radar, "extract", lambda force=False: True)
    assert list(callouts.targets()) == ["ar_x", "de_dust2", "de_nuke"]  # cbble has no VPK, night is dust2
    monkeypatch.setattr(subprocess, "run", fake_vrf({"ar_x"}, set()))
    err, out = io.StringIO(), io.StringIO()
    with redirect_stderr(err), redirect_stdout(out):
        assert callouts.main([]) == 0
    assert "callouts: ar_x:" in err.getvalue()
    assert out.getvalue() == "callouts: 4 names on 1 maps\n"  # nuke's entities did not decompile
    d = callouts.load()
    assert [e["name"] for e in d["de_dust2"]] == ["Alpha", "B", "C", "D"]
    # two maps were missed: the next run reads again, by itself; a map under 4 names is left out
    monkeypatch.setattr(subprocess, "run", fake_vrf(set(), {"de_dust2"}, broken=""))
    assert callouts.extract() is True and set(want := callouts.load()) == {"ar_x", "de_nuke"}
    assert want["ar_x"] == d["de_dust2"]
    # all read: up to date, no VRF call, until a map's VPK or the main one is newer
    f, main = radar.RADAR / callouts.INDEX, server / "pak01_dir.vpk"
    main.write_bytes(b"vpk")
    vpks = [main, *(server / "maps").iterdir()]
    for newer in (server / "maps" / "de_nuke.vpk", main):
        for x in (f, *vpks):
            os.utime(x, (1000, 1000))
        monkeypatch.setattr(subprocess, "run", None)
        assert callouts.extract() is True and f.stat().st_mtime == 1000
        os.utime(newer, (1010, 1010))
        monkeypatch.setattr(subprocess, "run", fake_vrf(set(), set(), broken=""))
        assert callouts.extract() is True and f.stat().st_mtime > 1010
        assert callouts.load() == want | {"de_dust2": d["de_dust2"]}


def test_a_map_that_cannot_be_read_keeps_its_names(server: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A CS2 update whose extraction fails: the names stay, and the file stays older than the VPK, so run.sh tries again."""
    monkeypatch.setattr(radar, "vrf", lambda: Path("/vrf"))
    f = radar.RADAR / callouts.INDEX
    monkeypatch.setattr(subprocess, "run", fake_vrf(set(), set(), broken=""))
    assert callouts.extract() is True and f.stat().st_mtime > 0
    full = callouts.load()
    monkeypatch.setattr(subprocess, "run", fake_vrf({"ar_x", "de_dust2", "de_nuke"}, set()))
    with redirect_stderr(io.StringIO()):
        assert callouts.extract(force=True) is True
    assert callouts.load() == full and f.stat().st_mtime == 0
    monkeypatch.setattr(subprocess, "run", fake_vrf({"pak01_dir"}, set(), broken=""))  # the maps, not the names
    assert callouts.extract() is True and f.stat().st_mtime == 0


@pytest.mark.parametrize(("ages", "runs"), [
    ({}, True), ({"overviews.json": 5}, True), ({"overviews.json": 5, "callouts.json": -5}, True),
    ({"overviews.json": -5, "callouts.json": 5}, True), ({"overviews.json": 5, "callouts.json": 5}, True),
    ({"overviews.json": 5, "callouts.json": 5, "gamefacts.json": -5}, True),
    ({"overviews.json": 5, "callouts.json": 5, "gamefacts.json": 5}, False)])
def test_run_sh_reads_again_when_either_file_is_older(tmp_path: Path, ages: dict[str, int], runs: bool) -> None:
    """run.sh's install_radar: seconds newer than the server's main VPK, per file; systemctl and systemd-run faked."""
    share, bin_ = tmp_path / ".local/share/cs2-coach", tmp_path / "bin"
    vpk = share / "cs2-server/game/csgo/pak01_dir.vpk"
    for d in (vpk.parent, share / "radar", bin_):
        d.mkdir(parents=True)
    vpk.write_bytes(b"vpk")
    os.utime(vpk, (1000, 1000))
    for name, age in ages.items():
        (share / "radar" / name).write_text("{}")
        os.utime(share / "radar" / name, (1000 + age, 1000 + age))
    for name, body in (("systemctl", "exit 3"), ("systemd-run", f'echo "$@" > {tmp_path}/ran')):
        (bin_ / name).write_text(f"#!/bin/sh\n{body}\n")
        (bin_ / name).chmod(0o755)
    run_sh = Path(callouts.__file__).parent.parent / "run.sh"
    r = subprocess.run(["bash", "-c", f'source "{run_sh}"; install_radar'], capture_output=True, text=True, timeout=20,
                       env={"HOME": str(tmp_path), "PATH": f"{bin_}:{os.environ['PATH']}"}, check=True)
    assert (tmp_path / "ran").exists() is runs, r.stdout + r.stderr
    assert ("up to date" in r.stdout) is not runs


def test_no_loc_no_maps_and_failures(server: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(radar, "vrf", lambda: Path("/vrf"))
    monkeypatch.setattr(subprocess, "run", fake_vrf({"pak01_dir"}, set()))
    assert callouts.read_loc(server) == {}
    (radar.RADAR / "overviews.json").write_text("{}")
    monkeypatch.setattr(radar, "extract", lambda force=False: True)
    out = io.StringIO()
    with redirect_stdout(out):
        assert callouts.main(["--force"]) == 0
    assert out.getvalue() == "callouts: no maps yet\n"

    def boom(force: bool = False) -> bool:
        raise OSError("disk")
    monkeypatch.setattr(radar, "extract", boom)
    err = io.StringIO()
    with redirect_stderr(err):
        assert callouts.main([]) == 1
    assert err.getvalue() == "callouts: disk\n"


def test_load_bad_files(server: Path) -> None:
    f = radar.RADAR / callouts.INDEX
    assert callouts.load() == {}
    f.write_text("[1]")
    assert callouts.load() == {}
    f.write_text('{"de_x": [], "bad": 1}')
    assert callouts.load() == {"de_x": []}


def test_run_passes_the_vrf(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(radar, "vrf", lambda: Path("/vrf"))
    seen = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: seen.append(cmd) or subprocess.CompletedProcess(cmd, 0, "out"))
    assert callouts._run("-i", Path("a")) == "out" and seen == [["/vrf", "-i", "a"]]
