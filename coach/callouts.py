"""Map callouts (place names) and their outlines on the radar, for the app's callouts trainer.

kuhy (2026-12-20): "I seem to be lacking knowledge about position names, and this sounds like
a perfect thing to be learned in cs2_coach even without need to play in game itself".

The names are the game's own: every map's VPK holds `env_cs_place` entities (the place the
HUD and the demos name, `LongA`), each with a brush model whose physics hulls are the area.
We read OUR server copy's map VPKs (never the Steam client's files) with Source2Viewer-CLI,
project every hull onto the radar (coach.radar's transform) as a 2D convex polygon, and name
it from the game's English localization ("LongA" -> "Long A"). The result is
~/.local/share/cs2-coach/radar/callouts.json beside the radar images (Valve's data stays out
of the repo):

    {"de_dust2": [{"place": "LongA", "name": "Long A",
                   "polys": [{"lower": false, "pts": [[x, y], ...]}, ...]}, ...]}

Usage: python -m coach.callouts [--force]   (refreshes coach.radar first; run.sh runs it)
"""
from __future__ import annotations

import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from coach import radar

INDEX = "callouts.json"
LOC = "resource/csgo_english.txt"
MIN_PLACES = 4  # fewer named places is no map to learn (arms race, previews)
_BLOCK = re.compile(r"====\d+====")
_HEX = re.compile(r"m_VertexPositions\s*=\s*#\[([0-9A-Fa-f\s]*)\]")
_FILE = re.compile(r"^\[\d+/\d+\]\s+(\S+)\s*$", re.M)


def _vec(block: str, key: str, default: tuple[float, float, float]) -> tuple[float, float, float]:
    m = re.search(rf"^{key}\s+\[([^\]]*)\]", block, re.M)
    try:
        x, y, z = (float(v) for v in m.group(1).split(",")) if m else default
    except ValueError:
        return default
    return x, y, z


def parse_places(text: str) -> list[dict]:
    """The env_cs_place entities of a decompiled .vents: place, origin, yaw, scale, model stem."""
    out = []
    for b in _BLOCK.split(text):
        if '"env_cs_place"' not in b:
            continue
        name = re.search(r'^place_name\s+"([^"]*)"', b, re.M)
        model = re.search(r'^model\s+resource_name:"([^"]*)"', b, re.M)
        if not name or not name.group(1) or not model:
            continue
        out.append({"place": name.group(1), "origin": _vec(b, "origin", (0.0, 0.0, 0.0)),
                    "yaw": _vec(b, "angles", (0.0, 0.0, 0.0))[1],
                    "scale": _vec(b, "scales", (1.0, 1.0, 1.0)),
                    "model": Path(model.group(1)).stem})
    return out


def parse_hulls(text: str) -> dict[str, list[list[tuple[float, float, float]]]]:
    """Model stem -> its hulls' vertices (local xyz) from a `-b PHYS` dump of the models."""
    out: dict[str, list] = {}
    heads = list(_FILE.finditer(text))
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        stem = Path(h.group(1)).name.removesuffix(".vmdl_c")
        hulls = []
        for m in _HEX.finditer(text, h.end(), end):
            raw = bytes.fromhex("".join(m.group(1).split()))
            n = len(raw) // 12
            if n >= 3:
                hulls.append([struct.unpack_from("<3f", raw, 12 * k) for k in range(n)])
        if hulls:
            out[stem] = hulls
    return out


def convex(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """The 2D convex hull of pts, counter-clockwise (Andrew's monotone chain)."""
    p = sorted(set(pts))
    if len(p) < 3:
        return p

    def half(seq: list) -> list:
        h: list = []
        for q in seq:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) \
                    - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(q)
        return h[:-1]
    return half(p) + half(p[::-1])


def _world(ent: dict, v: tuple[float, float, float]) -> tuple[float, float, float]:
    sx, sy, sz = ent["scale"]
    x, y, z = v[0] * sx, v[1] * sy, v[2] * sz
    c, s = math.cos(math.radians(ent["yaw"])), math.sin(math.radians(ent["yaw"]))
    ox, oy, oz = ent["origin"]
    return ox + x * c - y * s, oy + x * s + y * c, oz + z


def polygons(places: list[dict], hulls: dict, ov: dict) -> dict[str, list[dict]]:
    """Place -> its outlines in radar pixels, each on the lower floor or not."""
    out: dict[str, list[dict]] = {}
    for ent in places:
        for hull in hulls.get(ent["model"], []):
            w = [_world(ent, v) for v in hull]
            ring = convex([((x - ov["pos_x"]) / ov["scale"], (ov["pos_y"] - y) / ov["scale"]) for x, y, _ in w])
            if len(ring) < 3:
                continue
            z = (min(v[2] for v in w) + max(v[2] for v in w)) / 2
            lower = "lower_below" in ov and z < ov["lower_below"]
            out.setdefault(ent["place"], []).append(
                {"lower": lower, "pts": [[round(x, 1), round(y, 1)] for x, y in ring]})
    return out


def parse_loc(text: str) -> dict[str, str]:
    """Token (lower case) -> English text, from csgo_english.txt."""
    out: dict[str, str] = {}
    for k, v in re.findall(r'^\s*"([^"\n]+)"\s+"([^"\n]*)"', text, re.M):
        out.setdefault(k.lower(), v)
    return out


def display(place: str, loc: dict[str, str]) -> str:
    """The game's name of place, else its CamelCase split ("BackAlley" -> "Back Alley")."""
    return loc.get(place.lower()) or re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", place)


def build(places: list[dict], hulls: dict, ov: dict, loc: dict[str, str]) -> list[dict]:
    polys = polygons(places, hulls, ov)
    return sorted(({"place": p, "name": display(p, loc), "polys": v} for p, v in polys.items()),
                  key=lambda e: e["name"].lower())


def _run(*args: object) -> str:
    r = subprocess.run([str(radar.vrf()), *map(str, args)], capture_output=True, text=True,
                       errors="replace", timeout=300, check=True)
    return r.stdout


def map_vpk(name: str) -> Path:
    return radar.vpk().parent / "maps" / f"{name}.vpk"


def read_map(name: str, tmp: Path) -> tuple[list[dict], dict]:
    """The map's places and its models' hulls, from its VPK."""
    _run("-i", map_vpk(name), "-f", f"maps/{name}/entities/", "-o", tmp, "-q")
    ents = tmp / "maps" / name / "entities"
    _run("-i", ents / "default_ents.vents_c", "-o", tmp / "vents", "-d", "-q")
    vents = next((tmp / "vents").rglob("*.vents"), None)
    if vents is None:
        return [], {}
    return parse_places(vents.read_text(errors="replace")), parse_hulls(_run("-i", ents, "-e", "vmdl_c", "-b", "PHYS"))


def read_loc(tmp: Path) -> dict[str, str]:
    try:
        _run("-i", radar.vpk(), "-f", LOC, "-o", tmp, "-q")
        return parse_loc((tmp / LOC).read_text(encoding="utf-8", errors="replace"))
    except (OSError, subprocess.SubprocessError):
        return {}


def variant(name: str, names: set[str]) -> bool:
    """de_ancient_night is de_ancient again: one entry per map."""
    return any(name.startswith(o + "_") for o in names if o != name)


def targets() -> dict[str, dict]:
    """The radar maps with a map VPK on our server, variants left out."""
    ovs = radar.overviews()
    return {m: ov for m, ov in sorted(ovs.items()) if not variant(m, set(ovs)) and map_vpk(m).is_file()}


def extract(force: bool = False) -> bool:
    """Refresh callouts.json when a map VPK or the main one (the names; what run.sh compares) is newer. A map
    that cannot be read keeps the names it had, and the file is dated 0: the next run.sh reads it again. False
    when there is nothing to read."""
    maps = targets()
    if not maps:
        return False
    out = radar.RADAR / INDEX
    newest = max(f.stat().st_mtime for f in (radar.vpk(), *map(map_vpk, maps)) if f.is_file())
    if not force and out.is_file() and out.stat().st_mtime >= newest:
        return True
    old, index = load(), {}
    with tempfile.TemporaryDirectory() as tmp:
        loc = read_loc(Path(tmp) / "loc")
        missed = not loc
        for m, ov in maps.items():
            try:
                places, hulls = read_map(m, Path(tmp) / m)
            except (OSError, subprocess.SubprocessError) as e:
                print(f"callouts: {m}: {e}", file=sys.stderr)
                missed = True
                if m in old:
                    index[m] = old[m]
                continue
            got = build(places, hulls, ov, loc)
            if len(got) >= MIN_PLACES:
                index[m] = got
    out.write_text(json.dumps(index, separators=(",", ":")))
    if missed:
        os.utime(out, (0, 0))
    return True


def load() -> dict[str, list[dict]]:
    try:
        d = json.loads((radar.RADAR / INDEX).read_text())
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in d.items() if isinstance(v, list)} if isinstance(d, dict) else {}


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    try:
        radar.extract(force="--force" in args)  # the overviews it projects onto come first
        ok = extract(force="--force" in args)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"callouts: {e}", file=sys.stderr)
        return 1
    from coach import gamefacts  # it reads this module's names

    gamefacts.extract(force="--force" in args)
    d = load()
    print(f"callouts: {sum(map(len, d.values()))} names on {len(d)} maps" if ok else "callouts: no maps yet")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
