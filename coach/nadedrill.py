"""Lineups drill on our own server: good lineups, and his own habits, thrown from memory.

First the book (drills/lineups.json): standard smokes of each map, kuhy 2026-12-18: "would it
not be better to learn good ones? My nade throws are basically random". Each has where to
stand, the exact angles, the throw (a standing left click or a jumpthrow) and where it bursts
on our server (tools/peekserver/nadecal.py throws it there; one with no burst yet is left out).

Then his own: coach.analyze keeps each throw of his demos (coach.throws: where he stood
and aimed, his velocity, where it burst). The throws of one map are grouped: same side,
same kind (an incgrenade counts as a molotov), bursts within gamelog.LAND_R of the
group's first one. Only a group of HABIT throws or more is a spot (fewer: an improvised
throw, not worth repeating). A spot's target is the mean burst; its throw is the one that
burst nearest to it; the most repeated come first.

A spot of data/lineups.json (learned in console practice, coach.gamelog) that no spot
matches is added with no throw position ("pos": null): he walks there from spawn.

The NadeDrill plugin stands him on the spot facing the target (the aim is his to find:
from memory), gives him the nade and reads where it bursts. The first throw at a spot
is the one that counts. F8 (css_nade_show) puts his view on the exact angles (how a book
lineup is learned); that throw does not count. Plugin rows in csgo/nadedrill/results.jsonl:

    {"t", "session", "map", "spot", "label", "nade", "first", "shown",
     "land": [x, y, z] | null, "dist", "landed", "result": "landed|missed", "secs"}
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
BOOK = ROOT / "drills" / "lineups.json"
HABIT = 3           # match throws at one spot: from this many on it is his lineup, fewer were improvised
JUMP_VZ = 280.0     # u/s up at a jumpthrow's release (his demo jumpthrows: 227 to 278)
HOW = {"jumpthrow": "jumpthrow", "throw": "stand still, left click"}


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


def load_book(f: Path | None = None) -> dict[str, list[dict]]:
    """map -> the book's lineups (drills/lineups.json)."""
    try:
        b = json.loads((f or BOOK).read_text())
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in b.items() if not k.startswith("_")}


def book_spot(mp: str, e: dict, land: list[float] | None = None) -> dict:
    """A book lineup as a spot; `land`: the target instead of its burst (nadecal stages it so)."""
    k = kind(e["nade"])
    return {"map": mp, "nade": k, "weapon": weapon(k, e["side"]), "side": e["side"],
            "label": f"{e['side']} {e['name']} ({HOW[e['how']]})", "count": 0, "pos": e["pos"], "ang": e["ang"],
            "land": land or e["land"], "radius": gamelog.LAND_R[k],
            "vel": [0.0, 0.0, JUMP_VZ if e["how"] == "jumpthrow" else 0.0], "air": None,
            "source": "book", "id": e["id"], "how": e["how"], "learned": False}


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
        ss = [book_spot(mp, e) for e in good.get(mp, []) if e.get("land")]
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
            + 'echo "[cs2-coach] lineups: F8 = show the angles (that throw does not count)"\n')


def maps(candidates: list[str], folder: Path = OUT) -> list[str]:
    """Those of `candidates` that have spots."""
    return [m for m in candidates if spot_file(m, folder).exists()]


def session(mp: str, folder: Path = OUT, laps: int = 1, per_side: int = 5, tries: int = 3,
            show: bool = False) -> dict:
    """The drill part of the plugin's session.json: every book lineup of each side, then his
    habits up to `per_side` a side, topped up with practice lineups; `tries` throws a spot (the first counts);
    `show`: start each spot on the exact angles (a walkthrough, nothing counts)."""
    ss = json.loads(spot_file(mp, folder).read_text())
    pick = []
    for side in ("T", "CT"):
        good = [x for x in ss if x["side"] == side and x.get("source") == "book"]
        pick += good + [x for x in ss if x["side"] == side and x.get("source") != "book"][:max(0, per_side - len(good))]
    pick += [s for s in ss if s["side"] is None][:max(0, 2 * per_side - len(pick))]
    return {"laps": laps, "tries": tries, "show_angles": show, "spots": pick}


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
    for the ~0.2 s between weapon_fire and the release, unrecorded), a book lineup (count 0:
    its burst is this very throw's, nadecal) before his habits (their target is the mean
    burst of several, not the throw's), the fewest throws first, then smokes."""
    return math.hypot(*(s.get("vel") or [0.0, 0.0])[:2]) > MOVING, s["count"], s["nade"] != "smokegrenade"


def test_stage(tmp: Path, n: int) -> dict:
    """`n` demo spots of TEST_MAP (_replayable first) into tmp/nades/; two tries a spot, one
    lap. The plugin throws for the bot, every other first throw 20 degrees off, so both a
    landed and a missed throw show."""
    ss = sorted((s for s in test_spots(spot_file(TEST_MAP), spots) if s.get("pos")), key=_replayable)[:n]
    (tmp / "nades").mkdir(exist_ok=True)
    spot_file(TEST_MAP, tmp / "nades").write_text(json.dumps(ss))
    return {"folder": tmp / "nades", "laps": 1, "tries": 2, "per_side": n}


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    throws = [r for r in reps if "landed" in r]
    return [("a first throw landed on the target", any(r.get("first") and r["landed"] for r in throws)),
            ("a throw missed", any(not r["landed"] for r in throws)),
            ("every throw's burst was found", bool(throws) and all(r.get("land") for r in throws))]


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
