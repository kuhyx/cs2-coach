"""drills/lineups/ from cs2util.com: every curated lineup of each map, with where it bursts.

    uv run python tools/lineups_import.py [de_mirage ...]      # default: MAPS

kuhy 2026-12-18: "can't you put ALL good lineups there are?" The map's list pages
(cs2util.com/<map>/<smoke|flash|molotov|grenade>) carry its curated ("official") lineups,
not the community uploads: where to stand (setpos), the angles (setang), the throw (a jump
or not, the movement: standing, W, a step or two, ...; the mouse button) and where it
burst when cs2util recorded it in game (worldCoordinates.effectPosition). That burst is
the lineup's target ("land"): the throw simulator (tools/peekserver/nadecal.py) cannot
throw a running or a right-click lineup, and it missed 16 of 24 standing ones.

robots.txt asks for 5 s between requests: one map's four lists take 20 s.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from coach import nadedrill, nadetypos  # noqa: E402

SITE = "https://www.cs2util.com"
MAPS = ["de_mirage", "de_dust2", "de_inferno", "de_ancient", "de_anubis", "de_nuke", "de_overpass", "de_train"]
# cs2util's setpos is CS2's getpos: the EYE, not the feet (a Mirage T spawn lineup at z -103.97,
# the floor -167.97; his own demo throw from that spot 64.0 lower). The drill wants the origin.
EYE_Z = {"crouching": 46.0}   # a crouched eye; standing (any other movement): EYE_Z_STAND
EYE_Z_STAND = 64.0
TYPES = {"smoke": "smokegrenade", "molotov": "molotov", "flash": "flashbang", "grenade": "hegrenade"}
DELAY = 5.0
ABOUT = ("Curated lineups of cs2util.com (tools/lineups_import.py; kuhy 2026-12-18: learn good lineups, "
         "not his random ones; \"put ALL good lineups there are\"). pos/ang: setpos/setang; how: jumpthrow or "
         "throw; move: standing, W, running_one_step, ...; click: left, right or both; land: where it burst "
         "in cs2util's own recording (worldCoordinates.effectPosition).")


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "cs2-coach lineups import (personal practice tool)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def payload(html: str) -> str:
    """The page's React data: its self.__next_f.push([1, "..."]) strings, joined."""
    return "".join(json.loads(s) for s in re.findall(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', html))


def positions(html: str) -> list[dict]:
    """The list page's lineups (its "positions" array)."""
    text = payload(html)
    i = text.find('"positions":[')
    if i < 0:
        return []
    return json.JSONDecoder().raw_decode(text, i + len('"positions":'))[0]


# cs2util's "needJump" wrong (review 1798456040: 10 landings at 0 u/s up, both jumps over 800 u off)
STANDING = {"mirage-smoke-ct-spawn-smoke-from-tetris"}


def entry(mp: str, p: dict) -> dict | None:
    """A cs2util lineup as a book lineup; None when it lacks a setpos/setang or its burst."""
    wc = p.get("worldCoordinates")
    eff = wc.get("effectPosition") if isinstance(wc, dict) else None   # "$undefined": none recorded
    eff = eff if isinstance(eff, dict) and all(isinstance(eff.get(c), (int, float)) for c in "xyz") else None
    pos = p.get("pos")
    m = re.match(r"setpos\s+(\S+)\s+(\S+)\s+(\S+);\s*setang\s+(\S+)\s+(\S+)", pos if isinstance(pos, str) else "")
    nade = TYPES.get(p.get("type", ""))
    if p.get("isHidden") or p.get("isDeleted") or not (m and eff and nade):
        return None
    x, y, z, pitch, yaw = (float(v) for v in m.groups())
    side = {"t": "T", "ct": "CT"}.get(p.get("team", ""))
    if not side:
        return None
    en = (p.get("translations") or {}).get("en") or {}
    name = nadetypos.fix((en.get("name") or p["positionId"]).strip())   # cs2util's typos (coach.nadetypos)
    key = f"{mp[3:]}-{p['type']}-{p['positionId']}"
    return {"id": key, "side": side, "nade": nade, "name": name,
            "target": p.get("hotspotId") or p["positionId"], "callout": nadetypos.fix(callout(name, p.get("areas"))),
            "instruction": (en.get("instruction") or "").strip(),
            "how": "jumpthrow" if p.get("needJump") and key not in STANDING else "throw", "move": p.get("movement") or "standing",
            "click": p.get("mouseButton") or "left", "difficulty": p.get("difficulty"),
            "pos": [round(x, 2), round(y, 2), round(z - EYE_Z.get(p.get("movement") or "", EYE_Z_STAND), 2)], "ang": [round(pitch, 2), round(yaw, 2)],
            "land": [round(eff["x"], 1), round(eff["y"], 1), round(eff["z"], 1)],
            "src": f"{SITE}/{mp[3:]}/{p['type']}/{p['positionId']}"}


def callout(name: str, areas: object = None) -> str:
    """What a teammate would call: the target, "Window" of "Window Smoke From T Spawn"."""
    head = re.split(r"\s+from\s+", name, maxsplit=1, flags=re.I)[0]
    head = re.sub(r"\s*\b(smokes?|flash(bang)?|pop ?flash|molly|molotov|incendiary|he|grenade|nade|one[- ]way|fast|instant)\b\s*", " ", head, flags=re.I)
    head = " ".join(re.sub(r"\d+$", "", head).split())
    if not head and isinstance(areas, list) and areas and isinstance(areas[0], str):
        head = areas[0]
    return (head or name)[:1].upper() + (head or name)[1:]


def unique_names(es: list[dict]) -> None:
    """Two lineups of one name (another spawn spot, say) get a number: the drill's rows go by label."""
    seen: dict[tuple, int] = {}
    for e in es:
        k = (e["side"], e["name"].lower())
        seen[k] = seen.get(k, 0) + 1
        if seen[k] > 1:
            e["name"] = f"{e['name']} ({seen[k]})"


def load_map(mp: str, get=fetch, wait=time.sleep) -> list[dict]:
    out: list[dict] = []
    for i, t in enumerate(TYPES):
        if i:
            wait(DELAY)
        ps = positions(get(f"{SITE}/{mp[3:]}/{t}"))
        out += [e for p in ps if (e := entry(mp, p))]
    order = list(TYPES.values())
    out.sort(key=lambda e: (order.index(e["nade"]), e["side"] != "T"))
    unique_names(out)
    short: dict[tuple, str] = {}   # one call a target: the shortest of its lineups' ("Window", not "Fast Window")
    for e in out:
        k = (e["nade"], e["target"])
        short[k] = min(short.get(k, e["callout"]), e["callout"], key=len)
    for e in out:
        e["callout"] = short[(e["nade"], e["target"])]
    return out


def main(argv: list[str] | None = None, f: Path | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("maps", nargs="*", default=MAPS)
    args = ap.parse_args(argv)
    f = f or nadedrill.BOOK
    from tools.peekserver.nadecal import save
    f.mkdir(parents=True, exist_ok=True)
    (f / "README.md").write_text(ABOUT + "\n")
    for i, mp in enumerate(args.maps):
        if i:
            time.sleep(DELAY)
        es = load_map(mp)
        if not es:
            print(f"{mp}: no lineups read, kept as it was")
            continue
        by = {k: sum(e["nade"] == k for e in es) for k in TYPES.values()}
        print(f"{mp}: {len(es)} lineups ({', '.join(f'{n} {nadedrill.NAMES[k]}' for k, n in by.items())})", flush=True)
        # Saved map by map: a run cut short keeps the maps it got.
        save({mp: es}, f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
