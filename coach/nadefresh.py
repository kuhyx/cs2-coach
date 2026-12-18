"""The lineups drill's spot file rebuilt before a session that would read a stale one (review
1797595598: the HUD said "1/97", data/nades/nades_de_mirage.json still had "move": "W" and
running lineups, written before nadedrill.teachable(); 5 of the 10 spots served were hold-W
jumpthrows, 0/13 on them). coach.serverdrills launches the drill through session() here: a spot
file older than the book (drills/lineups/*.json) or coach/nadedrill.py, or with a spot that fails
teachable(), is written again (nadedrill.write()) first. The NadeDrill plugin drops a moving
lineup that still comes (Moving.cs)."""
from __future__ import annotations

import json
from pathlib import Path

from coach import nadedrill

# kuhy, 2026-12-18: "Instead of [the] utility on enemies drill ... separate drills just for learning
# smokes, separate for learning nice flashes and separate for learning all other nades, right now in
# this utility I am just throwing random nades and not learning anything". Each is the lineups
# drill (the NadeDrill plugin, its folder and its progress per lineup) on one kind of nade; "nades"
# is all of them (from 2026-12-19 off the rotation, as is "util", drills/drills.json "until").
KINDS: dict[str, tuple[str, ...] | None] = {
    "nades": None, "smokes": ("smokegrenade",), "flashes": ("flashbang",), "mollies": ("molotov", "hegrenade")}


def of(drill: str):
    """session() for one of KINDS: only its nades' lineups."""
    return lambda mp, **opts: session(mp, only=KINDS[drill], **opts)


def sources() -> list[Path]:
    """What a spot file is built from: the book and the code that writes it."""
    return [*nadedrill.BOOK.glob("*.json"), Path(nadedrill.__file__)]


def stale(mp: str, folder: Path | None = None, srcs: list[Path] | None = None) -> bool:
    """`mp`'s spot file is missing, unreadable, older than a source or has an untaught spot."""
    f = nadedrill.spot_file(mp, folder or nadedrill.OUT)
    try:
        at, ss = f.stat().st_mtime, json.loads(f.read_text())
    except (OSError, ValueError):
        return True
    newest = max((p.stat().st_mtime for p in (sources() if srcs is None else srcs) if p.exists()), default=0.0)
    return at < newest or not isinstance(ss, list) or not all(isinstance(s, dict) and nadedrill.teachable(s) for s in ss)


def session(mp: str, **opts) -> dict:
    """nadedrill.session(), the spot files written again first when `mp`'s is stale (not for
    `every`: a staged file, the self-test's and nadecal's, is kept as staged)."""
    if not opts.get("every") and stale(mp, opts.get("folder")):
        nadedrill.write(out=opts.get("folder") or nadedrill.OUT)
    return nadedrill.session(mp, **opts)
