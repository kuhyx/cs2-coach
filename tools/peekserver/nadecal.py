"""Where each book lineup (drills/lineups/) bursts on our server: the test server throws it.

    .venv/bin/python tools/peekserver/nadecal.py de_mirage [--minutes 20]

The nades self-test (tools/peekserver/e2e.py) on `map`, its test data the map's book
lineups: each aimed at its radar spot ("approx", at the thrower's height), two throws
each. The plugin throws for the bot with the lineup's angles (a jumpthrow with
nadedrill.JUMP_VZ up); the first throw of every other spot goes 20 degrees off, the
second never does. That second throw's burst becomes the lineup's "land", which the drill
aims him at (coach.nadedrill leaves a lineup with no "land" out). A burst further than
FAR from its radar spot is not kept (the lineup stays out) and is printed: check it by hand.

The book now comes from tools/lineups_import.py with cs2util's recorded bursts as "land";
this simulator cannot throw running or right-click lineups, so it is only a cross-check. A lineup
coach.nadesuspect flags target_suspect (his throws there burst together, off its target, nothing
wrong in their why) is staged again at his own bursts (nadesuspect.burst), never at this server's:
its formula is 94 to 151 u off cs2util's real bursts. With none of his yet, or his FAR from
cs2util's (the lineup itself may be off: check it by hand), it keeps its target and stays suspect.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import math
import sys
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from coach import e2eslot, nadedrill, nadeplan, nadesuspect, serverdrills
from tools.peekserver import e2e

DRILL = "nades"
FAR = 400.0   # units (2D) from the radar spot: the radar spots are rough, more is a wrong lineup


def staged(mp: str, book: dict) -> list[dict]:
    """The map's book lineups as spots, each aimed at its radar spot."""
    return [nadedrill.book_spot(mp, e, [*aim(e), e["pos"][2]]) for e in book.get(mp, [])]


def aim(e: dict) -> list[float]:
    """Its radar spot; a lineup of tools/lineups_import.py has none: its recorded burst."""
    return list(e.get("approx") or e["land"][:2])


def stage(mp: str, book: dict):
    def put(tmp: Path, n: int) -> dict:
        (tmp / "nades").mkdir(exist_ok=True)
        nadedrill.spot_file(mp, tmp / "nades").write_text(json.dumps(staged(mp, book)))
        return {"folder": tmp / "nades", "laps": 1, "tries": 2, "every": True}
    return put


def bursts(rows: list[dict]) -> dict[str, list[float]]:
    """label -> burst of its on-angle throw (the second)."""
    return {r["label"]: r["land"] for r in rows if "landed" in r and not r.get("first") and r.get("land")}


def first_bounces(rows: list[dict]) -> dict[str, list[float]]:
    """label -> first ground contact of its on-angle throw (the plugin's FirstBounce.cs)."""
    return {r["label"]: r["first_bounce"] for r in rows if "landed" in r and not r.get("first") and r.get("first_bounce")}


def apply(mp: str, book: dict, got: dict[str, list[float]], say=print,
          suspects: dict[str, list[float] | None] | None = None, firsts: dict[str, list[float]] | None = None) -> int:
    """Sets the bursts into `book` (one FAR from its radar spot: none; an imported lineup keeps
    cs2util's burst, only compared); a lineup in `suspects` is staged again at his burst there
    (nadesuspect.restage), never at the server's; `firsts` (first_bounces): each lineup's
    "first_bounce", the drill's "first bounce 140 u short" on an HE; returns how many burst within FAR."""
    n = 0
    for e, s in zip(book.get(mp, []), staged(mp, book)):
        if (fb := (firsts or {}).get(s["label"])) is not None:
            e["first_bounce"] = fb
        if s["label"] in (suspects or {}):
            n += suspect(e, s["label"], (suspects or {})[s["label"]], say)
            continue
        land = got.get(s["label"])
        if not land:
            say(f"  no burst: {s['label']}")
            continue
        d = math.dist(land[:2], aim(e))
        far = d > FAR
        if "approx" not in e:   # cs2util's recorded burst (tools/lineups_import.py): only compared
            say(f"  {s['label']}: {d:.0f} from cs2util's burst" + ("  << FAR: check it by hand" if far else ""))
            n += not far
            continue
        e["land"] = None if far else [round(c, 1) for c in land]
        n += not far
        say(f"  {s['label']}: {d:.0f} from its radar spot" + ("  << FAR, not kept: check it by hand" if far else ""))
    return n


def suspect(e: dict, label: str, his: list[float] | None, say=print) -> bool:
    """A target_suspect lineup: its target his own burst there (within FAR of cs2util's), else kept."""
    if his is None:
        say(f"  {label}: target suspect, kept: no 2 of his throws logged with their release burst together yet")
        return False
    d = math.dist(his[:2], aim(e))
    if d > FAR:
        say(f"  {label}: target suspect, his burst {d:.0f} from cs2util's  << FAR, kept: check it by hand")
        return False
    e["land"] = list(his)
    say(f"  {label}: target suspect, his burst {d:.0f} from cs2util's: staged again there")
    return True


CHUNK = 12000   # bytes: a book file stays under the commit guard's 15000


def save(book: dict, folder: Path) -> None:
    """drills/lineups/: each map's lineups in files of at most CHUNK bytes (<map>-01.json, ...),
    one lineup a line; a saved map's old files go first."""
    folder.mkdir(parents=True, exist_ok=True)
    for mp, es in book.items():
        if not isinstance(es, list):
            continue
        for old in folder.glob(f"{mp}-*.json"):
            old.unlink()
        chunks: list[list[str]] = [[]]
        for e in es:
            line = json.dumps(e)
            if chunks[-1] and sum(len(x) + 4 for x in chunks[-1]) + len(line) > CHUNK:
                chunks.append([])
            chunks[-1].append(line)
        for i, c in enumerate(chunks, 1):
            (folder / f"{mp}-{i:02d}.json").write_text("[\n" + ",\n".join(f" {x}" for x in c) + "\n]\n")


def main(argv: list[str] | None = None, f: Path | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("map")
    ap.add_argument("--minutes", type=float, default=20)
    args = ap.parse_args(argv)
    f = f or nadedrill.BOOK
    book = nadedrill.load_book(f)
    if not book.get(args.map):
        print(f"no book lineups on {args.map}")
        return 1
    sd = serverdrills.DRILLS[DRILL]
    test = dataclasses.replace(sd.selftest, map=args.map, stage=stage(args.map, book))  # type: ignore[arg-type]
    rows: list[dict] = []
    checks = e2e.checks

    def keep(drill: str, a: dict, *rest):
        rows.extend(serverdrills.rows(drill, a["server"]) if a.get("server") else [])
        return checks(drill, a, *rest)

    with mock.patch.dict(serverdrills.DRILLS, {DRILL: dataclasses.replace(sd, selftest=test)}), \
            mock.patch.object(e2e, "checks", keep):
        e2e.main(["--drill", DRILL, "--minutes", str(args.minutes)])
    sus = nadesuspect.restage([nadedrill.book_spot(args.map, e) for e in book[args.map] if e.get("land")],
                              nadeplan.past_rows(args.map))
    n = apply(args.map, book, bursts(rows), suspects=sus, firsts=first_bounces(rows))
    if n:
        save({args.map: book[args.map]}, f)
    print(f"{n} of {len(book[args.map])} lineups on {args.map} got their burst")
    return 0 if n == len(book[args.map]) else 1


if __name__ == "__main__":
    sys.exit(e2eslot.refused() or main())   # no build slot held for a wait
