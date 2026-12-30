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

from coach import nadeclosing, nadedrill, nadelift, naderesume, nadespare

# kuhy, 2026-12-18: "Instead of [the] utility on enemies drill ... separate drills just for learning
# smokes, separate for learning nice flashes and separate for learning all other nades, right now in
# this utility I am just throwing random nades and not learning anything". Each is the lineups
# drill (the NadeDrill plugin, its folder and its progress per lineup) on one kind of nade; "nades"
# is all of them (from 2026-12-19 off the rotation, as is "util", drills/drills.json "until").
# kuhy, 2026-12-21: "molotow and he lineups should be merged with flash lineups (but critically NOT with
# smoke lineups) into one drill": "flashes" is flash, molotov and HE; "mollies" ended that day.
KINDS: dict[str, tuple[str, ...] | None] = {
    "nades": None, "smokes": ("smokegrenade",), "flashes": ("flashbang", "molotov", "hegrenade"),
    "mollies": ("molotov", "hegrenade")}


def of(drill: str):
    """session() for one of KINDS: only its nades' lineups. `start_spot` is named (tests/test_resume_opts.py), as
    session()'s."""
    def kind(mp: str, start_spot: int = 0, more_maps: bool = False, **opts) -> dict:
        return session(mp, start_spot, more_maps, only=KINDS[drill], **opts)
    return kind


def _folder() -> Path:
    """The plugin's folder on his server (its state.json, results.jsonl)."""
    from coach import serverdrills   # serverdrills imports this module
    return serverdrills.folder("nades")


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


def session(mp: str, start_spot: int = 0, more_maps: bool = False, **opts) -> dict:
    """nadedrill.session(), the spot files written again first when `mp`'s is stale (not for
    `every`: a staged file, the self-test's and nadecal's, is kept as staged). `start_spot`
    (coach.history.resume after a crash) is ignored: nadeplan.plan() orders the lineups again from
    the plugin's rows, the crashed session's throws too, and its index would point at another
    lineup. It says a crash today on this map: coach.naderesume.carry() gives the crashed plan back
    as it was, for the plugin to go on in it (Resume.cs). A real session's plan is kept for that.
    `more_maps` (coach.refill.more): another map is left today, for a session with no spares
    (coach.nadenospare)."""
    keep = not opts.get("every") and "folder" not in opts
    if keep and start_spot and (body := naderesume.carry(mp, _folder())):
        return naderesume.fit(body, mp)
    if not opts.get("every") and stale(mp, opts.get("folder")):
        nadedrill.write(out=opts.get("folder") or nadedrill.OUT)
    laps = opts.pop("fill_laps", None)   # the self-test's: its blind laps, no spares
    cams = opts.pop("cam_probe", None)   # the self-test's landings (coach.nadecam)
    body = nadedrill.session(mp, **opts) | ({"cam_probe": cams} if cams else {})
    from coach import nadefocus   # it imports this module
    if laps or not opts.get("every"):   # spare lineups and a blind lap fill the block (coach.nadespare)
        body |= {"fill": True, "fill_laps": laps, "dead_laps": 1, "mastered": nadefocus.STAGED, "close_at": nadeclosing.TEST_AT, "spares": [], "spares_why": "no_spares"} if laps \
            else nadespare.extra(mp, body, opts.get("folder") or nadedrill.OUT, opts.get("only"), more_maps)
    if keep:
        naderesume.save(mp, body, _folder())
    return body


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None) -> dict:
    """nadedrill.score(); a resumed session's (its plugin's "resumed" row, Resume.cs) over the
    crashed session's rows and windows too (coach.naderesume.before): the two are one session, its
    first throws added up, as the plugin's HUD counts them on."""
    of = next((r.get("of") for r in rs if r.get("event") == "resumed"), None)
    old, at = naderesume.before(str(of)) if of else ([], [])
    return nadedrill.score(nadelift.lift(old + rs), None if wins is None else at + list(wins))
