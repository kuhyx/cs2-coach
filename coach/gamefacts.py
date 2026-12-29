"""The game's own numbers for the phone drills: what each gun costs, does and loses over distance,
the competitive money rules, and the Polish place names (kuhy, 2026-12-29: "economy drills, map
location and names drills (Polish and English) learning damage from specific weapons falloff").

Read from OUR server copy (never the Steam client's files), as coach.callouts reads the names:
scripts/weapons.vdata, items_game.txt (armor, kit) and resource/csgo_polish.txt from its VPK with Source2Viewer-CLI, the cash_*
lines from cfg/gamemode_competitive.cfg. So a game update changes the questions by itself. The result is
~/.local/share/cs2-coach/radar/gamefacts.json (Valve's data stays out of the repo):

    {"guns": [{"id": "ak47", "name": "AK-47", "price", "award", "damage", "armor", "falloff", "head",
               "pellets", "speed"}, ...], "items": {"smokegrenade": 300, "kevlar": 650, ...}, "cash": {"team_loser_bonus": 1400, ...}, "pl": {"LongA": "Dluga przy A", ...}}

Usage: python -m coach.gamefacts [--force]   (run.sh runs it after coach.callouts)
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from coach import callouts, radar, weapons

INDEX = "gamefacts.json"
VDATA = "scripts/weapons.vdata"
ITEMS = "scripts/items/items_game.txt"
POLISH = "resource/csgo_polish.txt"
FIELDS = {"price": "m_nPrice", "award": "m_nKillAward", "damage": "m_nDamage", "armor": "m_flArmorRatio",
          "falloff": "m_flRangeModifier", "head": "m_flHeadshotMultiplier", "pellets": "m_nNumBullets"}
NADES = ("flashbang", "smokegrenade", "hegrenade", "molotov", "incgrenade", "decoy")
GEAR = {"kevlar": "kevlar", "assaultsuit": "helmet", "defuser": "kit"}  # assaultsuit: vest and helmet
SKIP = ("taser",)  # one shot, always deadly in its reach: nothing to learn from its numbers
_BLOCK = re.compile(r"^\tweapon_([a-z0-9_]+) = *$", re.M)
_SPEED = re.compile(r"^\t\tm_flMaxSpeed = \[ ([\d.]+),", re.M)
_CASH = re.compile(r"^\s*(?:cash|mp)_(\w+)\s+(-?\d+)", re.M)


def parse_guns(text: str) -> list[dict]:
    """The guns of a decompiled weapons.vdata, those with every field, by coach.weapons' order."""
    parts = _BLOCK.split(text)
    blocks = dict(zip(parts[1::2], parts[2::2]))
    out = []
    for name, cls in weapons.WEAPONS.items():
        got = {k: re.search(rf"^\t\t{f} = (-?[\d.]+)\s*$", blocks.get(cls, ""), re.M) for k, f in FIELDS.items()}
        if cls not in SKIP and all(got.values()):
            speed = _SPEED.search(blocks[cls])
            out.append({"id": cls, "name": name} | {k: float(m.group(1)) for k, m in got.items()}
                       | {"speed": float(speed.group(1)) if speed else 250.0})
    return out


def parse_items(vdata: str, items: str) -> dict[str, int]:
    """What the nades (weapons.vdata) and the armor and kit (items_game.txt) cost."""
    parts = _BLOCK.split(vdata)
    out = {}
    for name, block in zip(parts[1::2], parts[2::2]):
        m = re.search(r"^\t\tm_nPrice = (\d+)", block, re.M)
        if name in NADES and m:
            out[name] = int(m.group(1))
    for name, key in GEAR.items():
        m = re.search(rf'"name"\s+"item_{name}".*?"in game price"\s+"(\d+)"', items, re.S)
        if m:
            out[key] = int(m.group(1))
    return out


def parse_cash(text: str) -> dict[str, int]:
    """The money rules: "team_loser_bonus", "player_bomb_planted", "startmoney", "maxmoney", ..."""
    return {k: int(v) for k, v in _CASH.findall(text)}


def extract(force: bool = False) -> bool:
    """Refresh gamefacts.json when the VPK is newer; False when it could not be read (the old file stays)."""
    vpk, out = radar.vpk(), radar.RADAR / INDEX
    if not vpk.is_file():
        return False
    if not force and out.is_file() and out.stat().st_mtime >= vpk.stat().st_mtime:
        return True
    try:
        with tempfile.TemporaryDirectory() as tmp:
            callouts._run("-i", vpk, "-f", VDATA + "_c", "-o", tmp, "-d", "-q")
            callouts._run("-i", vpk, "-f", ITEMS, "-o", tmp, "-q")
            callouts._run("-i", vpk, "-f", POLISH, "-o", tmp, "-q")
            vdata = (Path(tmp) / VDATA).read_text(errors="replace")
            guns, items = parse_guns(vdata), parse_items(vdata, (Path(tmp) / ITEMS).read_text(errors="replace"))
            loc = callouts.parse_loc((Path(tmp) / POLISH).read_text(encoding="utf-8", errors="replace"))
        cash = parse_cash((vpk.parent / "cfg" / "gamemode_competitive.cfg").read_text(errors="replace"))
    except (OSError, subprocess.SubprocessError) as e:
        print(f"gamefacts: {e}", file=sys.stderr)
        return False
    names = {e["place"] for places in callouts.load().values() for e in places}
    pl = {p: callouts.display(p, loc) for p in sorted(names)}
    out.write_text(json.dumps({"guns": guns, "items": items, "cash": cash, "pl": pl}, ensure_ascii=False))
    return bool(guns and cash)


def load() -> dict:
    """{"guns", "items", "cash", "pl"}; empty ones before the first extract."""
    try:
        d = json.loads((radar.RADAR / INDEX).read_text())
    except (OSError, ValueError):
        d = {}
    return {"guns": [], "items": {}, "cash": {}, "pl": {}} | (d if isinstance(d, dict) else {})


def main(argv: list[str] | None = None) -> int:
    return 0 if extract("--force" in (sys.argv[1:] if argv is None else argv)) else 1


if __name__ == "__main__":
    sys.exit(main())
