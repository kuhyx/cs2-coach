"""Lineups drill on our own server: good lineups, learned as on a nade training map, then
thrown from memory, then on a call alone ("Smoke: Window"), kuhy 2026-12-18: "I want to master
nades to the point where someone goes 'throw smoke to smoke out this position' and I can just
do it ... the point is to increase utility usage".

The book (drills/lineups/): every curated lineup of cs2util.com (tools/lineups_import.py), kuhy:
"would it not be better to learn good ones?", "can't you put ALL good lineups there are?": where
to stand, the exact angles, the throw (jump, movement, mouse button) and where it bursts
(cs2util's recording). Only throws standing or crouched for now (teachable). Each goes
learn -> aim -> call; coach.nadeplan picks a session's.

His own throws are not offered (kuhy: "my own throws are silly"); the spot files keep them
for the self-test and to serve the book's like them first (coach.nadehabit): demo throws
(coach.throws) grouped by side, kind and burst within gamelog.LAND_R, HABIT or more a spot. A data/lineups.json spot no spot matches: "pos": null.

NadeDrill, by stage: learn stands him on the spot on the exact angles, marks drawn; aim
there facing the target (his own aim, landing ring only); call at his side's spawn, only the
call on the HUD. It gives the nade, reads the burst; the first throw at a spot counts. A miss
says why (off the ring, "aim 4° HIGHER", no jump). A miss, or 45 s from spawn / 30 s on
the spot with no throw ("stuck" row, a miss), gives the next try more help (call -> on the
spot -> marks and exact angles). F8: the angles now, that throw does not count. Rows in
csgo/nadedrill/results.jsonl:

    {"t", "session", "map", "spot", "label", "nade", "first", "retest", "shown",
     "land": [x, y, z] | null, "dist", "landed", "result": "landed|missed|wrong_lineup|bounced", "secs", "how": "stuck"|...,
     "stage": "learn|aim|call", "view": the marks shown on this throw, "why": a miss's reason,
     "level": blind|hints|fade|test (the plugin's Tally.Level at the throw), "passed": the spot passed,
     "release_t": unix time of the release (null: stuck; coach.nadeframes),
     "paused_s": seconds paused since the last row (no input 3 s, the scoreboard; not in "secs")|null, "idle_s" (coach.nadeidle),
     "foreign_bursts": bursts of the same kind in the flight not of his throw (left alone),
     "leftover_smoke": grenades/smokes/fires still there 0.5 s after the clear before it (cleared again),
     "drift": [dpitch, dyaw] his view moved from the exact angles he was put on to the release
              (pitch + down, yaw + left; null: he aimed himself),
     "jump_ms": his release less his jump press, "click": left|right|both, "vz": up at the release,
     "suspect": a target_suspect spot's throw, not counted (coach.nadesuspect),
     "wrong_lineup": the set's sibling, else the session's lineup, a missed first throw burst on (coach.nadesets, nadewrongcall)|null,
     "pair_call": a lap rep of a wrong call's two lineups, served as calls (coach.nadewrongcall),
     "bounce_at": [x, y, z] where a "bounced" miss hit the wall in front (Bounce.cs)|null,
     "first_bounce", "first_bounce_off": coach.nadefirstbounce,
     "rush": true if a MISS released within 1 s on the spot and over 12° off (coach.naderush: no aim error; a throw that landed is never judged by its time),
     "pictured": degrees his view was put back on the exact angles in a counted miss's picture before it|null,
     "stand_off": [dx, dy] his feet less the pos at the release, "stand_ring": the spot's rings back (coach.nadestand), "aim_in_range", "fragile" (coach.nadefragile), "aim_01", "knife_edge" (coach.nadeknife),
     "placed": his state and view after the place (nadeheld, nadeplaced)}
    {"t", "session", "map", "event": "jump_blocked", "spot", "label", "jump_ms", "vz", ...: the server held his jump, no throw (coach.nadeheld)}
    {"t", "session", "map", "event": "complete|timeup", "throws", "spots", "idle_s"}

score() gives landed_of_5: of the last 5 first throws (not shown) that test his memory
(coach.nadescore), how many burst within the spot's radius; and passed_spots, the spots passed.

    python -m coach.nadedrill          # write data/nades/nades_<map>.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from coach import gamelog, nadehabit, nadescore, setups, skipped
from coach.keyscfg import keys_cfg
from coach.paths import ROOT
from coach.xhairreplay import median

OUT = ROOT / "data" / "nades"
CLIENT_CFG = "cs2coach_nades"
ORDER = ["smokegrenade", "molotov", "flashbang", "hegrenade"]     # decoys are no lineups
MOVING = 10.0   # u/s: a throw faster than this is a running one
NAMES = {"smokegrenade": "smoke", "molotov": "molotov", "flashbang": "flash", "hegrenade": "HE"}
BOOK = ROOT / "drills" / "lineups"   # <map>-<nn>.json: a list of lineups each, in order
HABIT = 3           # match throws at one spot: from this many on it is his lineup
JUMP_VZ = 280.0     # u/s up at a jumpthrow's release (his demo jumpthrows: 227 to 278)
HOW = {"jumpthrow": "jumpthrow", "throw": "stand still, left click"}
MOVES = {"W": "hold W", "running_one_step": "run one step", "running_two_steps": "run two steps",
         "walking_one_step": "walk one step", "walking_two_steps": "walk two steps", "crouching": "crouch",
         "running_left": "hold A", "running_right": "hold D", "running": "run"}
CLICKS = {"right": "right click", "both": "left+right click"}


LADDER = 1 + 3 * 2  # tries a spot needs to pass after a missed blind throw: 2 in a row with the marks,
#                     the marks for 3 s, a blind test (plugin Tally.InARow); a real session never has fewer
BASIC = ("standing", "crouching")  # taught for now: standing or crouched, thrown or jumpthrown


def teachable(e: dict) -> bool:
    """A book lineup with a burst, thrown standing or crouched (kuhy, 2026-12-18: hold W
    jumpthrows are "way too complicated", first master jump, regular, crouch and crouch jump
    throws). Throws on the move wait, as does cs2util's "other" (only its video shows it)."""
    return bool(e.get("land")) and (e.get("move") or "standing") in BASIC


def how_text(e: dict) -> str:
    """How a book lineup is thrown: "stand still, left click", "hold W, jumpthrow, right click", ..."""
    move, click = MOVES.get(e.get("move") or "standing"), CLICKS.get(e.get("click") or "left")
    if not move and not click:
        return HOW[e["how"]]
    parts = [move or "stand still", "jumpthrow" if e["how"] == "jumpthrow" else "throw"]
    return ", ".join(parts + ([click] if click else []))


def kind(nade: str) -> str:
    return "molotov" if nade == "incgrenade" else nade


def weapon(k: str, side: str | None) -> str:
    """The classname he gets: a CT's molotov is an incendiary."""
    return "weapon_incgrenade" if k == "molotov" and side == "CT" else f"weapon_{k}"


def groups(throws: list[dict]) -> list[list[dict]]:
    """Throws with a burst, grouped by side, kind and burst within LAND_R of the group's first
    (habit groups near each other: one, coach.nadehabit)."""
    gs: list[list[dict]] = []
    for t in throws:
        k = kind(t.get("nade") or "")
        if not t.get("land") or k not in ORDER:
            continue
        for g in gs:
            if (g[0]["side"], kind(g[0]["nade"])) == (t.get("side"), k) \
                    and math.dist(g[0]["land"], t["land"]) <= gamelog.LAND_R[k]:
                g.append(t)
                break
        else:
            gs.append([t])
    return nadehabit.merge(gs, HABIT)


def load_book(folder: Path | None = None) -> dict[str, list[dict]]:
    """map -> the book's lineups (drills/lineups/<map>-<nn>.json, joined in file order)."""
    book: dict[str, list[dict]] = {}
    for f in sorted((folder or BOOK).glob("*-*.json")):
        try:
            es = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        book.setdefault(f.stem.rsplit("-", 1)[0], []).extend(es if isinstance(es, list) else [])
    return book


def title(name: str) -> str:
    """cs2util's name; 13 have only their slug ("a-site-cross-smoke"): "A Site Cross Smoke"."""
    return name.replace("-", " ").title() if " " not in name and "-" in name else name


def book_spot(mp: str, e: dict, land: list[float] | None = None) -> dict:
    """A book lineup as a spot; `land`: the target instead of its burst (nadecal stages it so)."""
    k = kind(e["nade"])
    return {"map": mp, "nade": k, "weapon": weapon(k, e["side"]), "side": e["side"],
            "label": f"{e['side']} {title(e['name'])} ({how_text(e)})", "count": 0, "pos": e["pos"], "ang": e["ang"],
            "land": land or e["land"], "radius": gamelog.LAND_R[k],
            "vel": [0.0, 0.0, JUMP_VZ if e["how"] == "jumpthrow" else 0.0], "air": None,
            "source": "book", "id": e["id"], "how": e["how"], "move": e.get("move") or "standing",
            "click": e.get("click") or "left", "difficulty": e.get("difficulty"), "learned": False,
            "callout": e.get("callout") or e["name"], "instruction": e.get("instruction") or "", "first_bounce": e.get("first_bounce")}


def spots(matches: list[dict], book: dict | None = None, good: dict | None = None) -> dict[str, list[dict]]:
    """map -> spots: the book's (`good`) first, then his habits, the most repeated first; then the
    practice lineups (`book`) no spot matches."""
    book = gamelog.load_lineups() if book is None else book
    good = load_book() if good is None else good
    by_map: dict[str, list[dict]] = {}
    for m in matches:
        if m.get("map"):
            by_map.setdefault(m["map"], []).extend(m.get("throws") or [])
    out: dict[str, list[dict]] = {}
    for mp in sorted(set(by_map) | set(book) | set(good)):
        known = book.get(mp) or []
        ss = [book_spot(mp, e) for e in good.get(mp, []) if teachable(e)]
        ss += sorted((nadehabit.spot(mp, g, known) for g in groups(by_map.get(mp, [])) if len(g) >= HABIT),
                     key=lambda s: (-s["count"], ORDER.index(s["nade"])))
        for b in known:
            k = kind(b.get("nade", ""))
            if k in ORDER and not any(s["nade"] == k and math.dist(s["land"], b["pos"]) <= s["radius"] for s in ss):
                ss.append({"map": mp, "nade": k, "weapon": weapon(k, None), "side": None,
                           "label": f"{NAMES[k]} you learned in practice", "count": 0, "pos": None, "ang": None,
                           "land": b["pos"], "radius": gamelog.LAND_R[k], "vel": None, "air": None,
                           "source": "lineups", "learned": True})
        if ss:
            out[mp] = ss
    return out


def spot_file(mp: str, folder: Path = OUT) -> Path:
    return folder / f"nades_{mp}.json"


def write(matches: list[dict] | None = None, out: Path = OUT, book: dict | None = None,
          good: dict | None = None) -> list[Path]:
    """data/nades/nades_<map>.json for every map with book lineups, habits or practice lineups."""
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for mp, ss in spots(setups.load_matches() if matches is None else matches, book, good).items():
        f = spot_file(mp, out)
        f.write_text(json.dumps(ss, separators=(",", ":")))
        written.append(f)
    (out / f"{CLIENT_CFG}.cfg").write_text(client_cfg())
    return written


def client_cfg() -> str:
    return (keys_cfg("lineups", "nadedrill", "nade", "this spot again")
            + 'bind "F8" "css_nade_show"\n'
            + 'echo "[cs2-coach] lineups: stuck? help comes on its own; F8 = the angles now (that throw does not count)"\n')


def maps(candidates: list[str], folder: Path = OUT) -> list[str]:
    """Those of `candidates` that have spots."""
    return [m for m in candidates if spot_file(m, folder).exists()]


def session(mp: str, folder: Path = OUT, laps: int = 1, tries: int = 20, show: bool = False,
            every: bool = False, stuck: float | None = None, taught: str | None = None,
            only: tuple[str, ...] | None = None) -> dict:
    """The drill part of the plugin's session.json: coach.nadeplan.plan()'s book lineups only
    (kuhy 2026-12-18: "my own throws are silly ... I want to learn good ones, pre prepared");
    `tries`: most throws a spot, a ceiling (at least LADDER on a real session; the plugin moves a
    spot on once passed or after 3 misses in a row at one level, review 1797593309); `show`: start each spot on the exact angles
    (nothing counts); `every`: a staged spot file as it is, each on its spot ("aim" unless staged
    otherwise; the self-test and tools/peekserver/nadecal.py), never his real one (review
    1797593309: a session served all 94, each at "aim", 0/41); `stuck`: seconds with no throw that
    are stuck (None: the plugin's 45 s from spawn, 30 s on the spot); `taught`: the self-test's staged
    rows, Taught.Check runs on its test session with them. `only`: these nades' lineups (coach.nadefresh.KINDS).
    "plan": how many it took."""
    from coach import nadeplan, nadesuspect   # nadeplan imports this module
    if every and folder == OUT:
        raise ValueError("every: a staged spot file only, a real session takes nadeplan.plan()'s")
    ss = [s for s in skipped.read("NadeDrill", mp, spot_file(mp, folder)) if not only or s.get("nade") in only]
    rows = [] if every else nadeplan.past_rows(mp)
    pick = [{**s, "stage": s.get("stage") or "aim"} for s in ss] if every else nadesuspect.mark(nadeplan.plan(ss, rows, recall=True), rows)
    return {"laps": laps, "tries": tries if every else max(tries, LADDER), "show_angles": show, "stuck_s": stuck, "spots": pick,
            "plan": nadeplan.counts(pick) | {"every": every}} | ({"taught_from": taught} if taught else {})


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """landed_of_5 of the last 5 tests (coach.nadescore), how far the firsts burst, passed_spots."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    reps = [r for r in rs if "landed" in r and inside(r)]
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    end = ends[-1] if ends else {}
    first = [r for r in reps if r.get("first") and not r.get("shown") and not r.get("suspect")]
    hit = sum(bool(r["landed"]) for r in first)
    return {
        "throws": len(reps), "tried": len(first), "landed": hit,
        "landed_pct": round(100 * hit / len(first), 1) if first else None,
        "passed_spots": len({(r.get("session"), r.get("spot")) for r in reps if r.get("passed")}),
        "dist": median([r["dist"] for r in first if isinstance(r.get("dist"), (int, float))]),
        "complete": end.get("event") == "complete", "ended": end.get("event"), "ended_t": end.get("t"),
    } | nadescore.firsts(reps, first)


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
