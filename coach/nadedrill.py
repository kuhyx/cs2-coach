"""Lineups drill on our own server: good lineups, learned as on a nade training map, then
thrown from memory, then on a call alone ("Smoke: Window"), kuhy 2026-12-18: "I want to master
nades to the point where someone goes 'throw smoke to smoke out this position' and I can just
do it ... the point is to increase utility usage".

The book (drills/lineups/): every curated lineup of cs2util.com (tools/lineups_import.py), kuhy:
"would it not be better to learn good ones?", "can't you put ALL good lineups there are?": where
to stand, the exact angles, the throw (jump, movement, mouse button) and where it bursts
(cs2util's recording). Each goes learn -> aim -> call; coach.nadeplan picks a session's.

His own throws are not offered (kuhy: "my own throws are silly ... not rehearsed"); the spot
files still carry them for the self-test: his demo throws (coach.throws) grouped by side, kind
and burst within gamelog.LAND_R, HABIT or more a spot (groups(), spot()). A spot of
data/lineups.json (console practice, coach.gamelog) no spot matches has "pos": null.

The NadeDrill plugin, by the spot's stage: learn stands him on the spot on the exact angles
with the marks drawn; aim stands him there facing the target (the aim his own, the landing
ring only); call puts him at his side's spawn with only the call on the HUD. It gives him
the nade and reads where it bursts. The first throw at a spot is the one that counts. A miss
says why (off the stand ring, the aim off by so many degrees, no jump). Stuck is seen, not asked
for: a miss, or 45 s from spawn / 30 s on the spot with no throw (a "stuck" row, a missed
throw), gives the next try one step more help (call -> on the spot -> marks and exact angles).
F8 (css_nade_show) shows the angles at once; that throw does not count. Plugin rows in
csgo/nadedrill/results.jsonl:

    {"t", "session", "map", "spot", "label", "nade", "first", "shown",
     "land": [x, y, z] | null, "dist", "landed", "result": "landed|missed", "secs", "how": "stuck"|...,
     "stage": "learn|aim|call", "view": the marks shown on this throw, "why": a miss's reason}
    {"t", "session", "map", "event": "complete|timeup", "throws", "spots"}

score() gives landed_of_5 like coach.gamelog.landed: of the first throws (not shown),
how many burst within the spot's radius, at most 5.

    python -m coach.nadedrill          # write data/nades/nades_<map>.json
"""
from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

from coach import gamelog, setups
from coach.paths import ROOT
from coach.peekreplay import keys_cfg, pretty
from coach.xhairreplay import TEST_MAP, median, test_spots

OUT = ROOT / "data" / "nades"
CLIENT_CFG = "cs2coach_nades"
ORDER = ["smokegrenade", "molotov", "flashbang", "hegrenade"]     # decoys are no lineups
MOVING = 10.0   # u/s: a throw faster than this is a running one
NAMES = {"smokegrenade": "smoke", "molotov": "molotov", "flashbang": "flash", "hegrenade": "HE"}
BOOK = ROOT / "drills" / "lineups"   # <map>-<nn>.json: a list of lineups each, in order
HABIT = 3           # match throws at one spot: from this many on it is his lineup, fewer were improvised
JUMP_VZ = 280.0     # u/s up at a jumpthrow's release (his demo jumpthrows: 227 to 278)
HOW = {"jumpthrow": "jumpthrow", "throw": "stand still, left click"}
MOVES = {"W": "hold W", "running_one_step": "run one step", "running_two_steps": "run two steps",
         "walking_one_step": "walk one step", "walking_two_steps": "walk two steps", "crouching": "crouch",
         "running_left": "hold A", "running_right": "hold D", "running": "run"}
CLICKS = {"right": "right click", "both": "left+right click"}


def teachable(e: dict) -> bool:
    """A book lineup the drill can teach: it has a burst, and a movement the label can say
    (cs2util's "other", a movement only its video shows, is left out)."""
    return bool(e.get("land")) and (e.get("move") or "standing") in ("standing", *MOVES)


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
    """Throws with a burst, grouped by side, kind and burst within LAND_R of the group's first."""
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
    return gs


def _known(book: list[dict], k: str, land: list[float]) -> bool:
    return any(kind(s.get("nade", "")) == k and math.dist(s["pos"], land) <= gamelog.LAND_R[k] for s in book)


def spot(mp: str, g: list[dict], book: list[dict]) -> dict:
    k = kind(g[0]["nade"])
    land = [round(statistics.fmean(t["land"][i] for t in g), 1) for i in range(3)]
    rep = min(g, key=lambda t: math.dist(t["land"], land))
    x, y, z, yaw, pitch = rep["from"]
    side = rep.get("side")
    return {"map": mp, "nade": k, "weapon": weapon(k, side), "side": side,
            "label": f"{side or '?'} {NAMES[k]} from {pretty(rep.get('place'))}", "count": len(g),
            "pos": [x, y, z], "ang": [pitch, yaw], "land": land, "radius": gamelog.LAND_R[k],
            "vel": rep.get("vel") or [0.0, 0.0, 0.0], "air": rep.get("air_s"), "source": "demo",
            "learned": _known(book, k, land)}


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
            "callout": e.get("callout") or e["name"], "instruction": e.get("instruction") or ""}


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
        ss += sorted((spot(mp, g, known) for g in groups(by_map.get(mp, [])) if len(g) >= HABIT),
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
            every: bool = False, stuck: float | None = None) -> dict:
    """The drill part of the plugin's session.json: coach.nadeplan.plan()'s book lineups only
    (kuhy 2026-12-18: "my own throws are silly ... I want to learn good ones, pre prepared");
    `tries`: most throws a spot (passed: 2 blind in a row, plugin Tally.Level); `show`: start each spot on the exact angles
    (nothing counts); `every`: the spot file as it is, each on its spot (the self-test and
    tools/peekserver/nadecal.py stage their own); `stuck`: seconds with no throw that are stuck
    (None: the plugin's 45 s from spawn, 30 s on the spot)."""
    from coach import nadeplan   # nadeplan imports this module
    ss = json.loads(spot_file(mp, folder).read_text())
    pick = [{**s, "stage": "aim"} for s in ss] if every else nadeplan.plan(ss, nadeplan.past_rows(mp))
    return {"laps": laps, "tries": tries, "show_angles": show, "stuck_s": stuck, "spots": pick}


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """landed_of_5 of the first throws, and how far they burst from the target."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    reps = [r for r in rs if "landed" in r and inside(r)]
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    end = ends[-1] if ends else {}
    first = [r for r in reps if r.get("first") and not r.get("shown")]
    hit = sum(bool(r["landed"]) for r in first)
    return {
        "throws": len(reps), "tried": len(first), "landed": hit,
        "landed_of_5": min(5, hit) if first else None,
        "landed_pct": round(100 * hit / len(first), 1) if first else None,
        "dist": median([r["dist"] for r in first if isinstance(r.get("dist"), (int, float))]),
        "complete": end.get("event") == "complete", "ended": end.get("event"), "ended_t": end.get("t"),
    }


# ---- the headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py)

def _replayable(s: dict) -> tuple:
    """Spots the plugin's throw reproduces first: a standing throw (a running one moves on
    for the ~0.2 s between weapon_fire and the release, unrecorded; a book lineup's "move" says
    it), then a jumpthrow or a right or both-button one (the plugin throws CS:GO's full-strength
    formula, a jump JUMP_VZ up); his habits before the book (that formula is not CS2's: a book
    lineup's target is cs2util's real burst, 94 and 151 units from the formula's on Dust2,
    e2e 2026-12-18; a habit's target is near his own throw's), the fewest throws first, then smokes."""
    moving = math.hypot(*(s.get("vel") or [0.0, 0.0])[:2]) > MOVING or s.get("move", "standing") not in ("standing", "crouching")
    return moving, s.get("how") == "jumpthrow" or s.get("click", "left") != "left", s.get("source") == "book", s["count"], \
        s["nade"] != "smokegrenade"


def test_stage(tmp: Path, n: int) -> dict:
    """`n` demo spots of TEST_MAP (_replayable first) into tmp/nades/; three tries a spot, one
    lap, stuck after 3 s. The plugin throws for the bot; every other spot it throws nothing first
    (stuck: the next try gets the marks), then 20 degrees off, then exact, so a landed, a missed
    and a stuck throw show."""
    ss = sorted((s for s in test_spots(spot_file(TEST_MAP), spots) if s.get("pos")), key=_replayable)[:n]
    (tmp / "nades").mkdir(exist_ok=True)
    spot_file(TEST_MAP, tmp / "nades").write_text(json.dumps(ss))
    return {"folder": tmp / "nades", "laps": 1, "tries": 3, "every": True, "stuck": 3.0}


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    rows = [r for r in reps if "landed" in r]
    throws = [r for r in rows if r.get("how") != "stuck"]
    helped = [b for a, b in zip(rows, rows[1:]) if a.get("how") == "stuck" and b.get("spot") == a.get("spot")]
    return [("a first throw landed on the target", any(r.get("first") and r["landed"] for r in throws)),
            ("a throw missed", any(not r["landed"] for r in throws)),
            ("every throw's burst was found", bool(throws) and all(r.get("land") for r in throws)),
            ("a stuck spot (no throw) was a missed first throw, the next try had the marks",
             any(r.get("first") and not r["landed"] for r in rows if r.get("how") == "stuck")
             and bool(helped) and all(r.get("view") == "hints" for r in helped))]


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
