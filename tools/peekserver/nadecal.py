"""Where each book lineup (drills/lineups.json) bursts on our server: the test server throws it.

    uv run python tools/peekserver/nadecal.py de_mirage [--minutes 20]

The nades self-test (tools/peekserver/e2e.py) on `map`, its test data the map's book
lineups: each aimed at its radar spot ("approx", at the thrower's height), two throws
each. The plugin throws for the bot with the lineup's angles (a jumpthrow with
nadedrill.JUMP_VZ up); the first throw of every other spot goes 20 degrees off, the
second never does. That second throw's burst becomes the lineup's "land", which the drill
aims him at (coach.nadedrill leaves a lineup with no "land" out). A burst further than
FAR from its radar spot is not kept (the lineup stays out) and is printed: check it by hand.

The book now comes from tools/lineups_import.py with cs2util's recorded bursts as "land";
this simulator cannot throw running or right-click lineups, so it is only a cross-check.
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

from coach import nadedrill, serverdrills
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
        return {"folder": tmp / "nades", "laps": 1, "tries": 2, "per_side": 0}
    return put


def bursts(rows: list[dict]) -> dict[str, list[float]]:
    """label -> burst of its on-angle throw (the second)."""
    return {r["label"]: r["land"] for r in rows if "landed" in r and not r.get("first") and r.get("land")}


def apply(mp: str, book: dict, got: dict[str, list[float]], say=print) -> int:
    """Sets the bursts into `book` (one FAR from its radar spot: none; an imported lineup keeps
    cs2util's burst, only compared); returns how many burst within FAR."""
    n = 0
    for e, s in zip(book.get(mp, []), staged(mp, book)):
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


def save(book: dict, f: Path) -> None:
    """drills/lineups.json, one lineup a line."""
    lines = ["{"]
    keys = list(book)
    for i, k in enumerate(keys):
        end = "," if i < len(keys) - 1 else ""
        if not isinstance(book[k], list):
            lines.append(f" {json.dumps(k)}: {json.dumps(book[k])}{end}")
            continue
        lines.append(f" {json.dumps(k)}: [")
        lines += [f"  {json.dumps(e)}" + ("," if j < len(book[k]) - 1 else "") for j, e in enumerate(book[k])]
        lines.append(f" ]{end}")
    f.write_text("\n".join(lines + ["}"]) + "\n")


def main(argv: list[str] | None = None, f: Path | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("map")
    ap.add_argument("--minutes", type=float, default=20)
    args = ap.parse_args(argv)
    f = f or nadedrill.BOOK
    book = json.loads(f.read_text())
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
    n = apply(args.map, book, bursts(rows))
    if n:
        save(book, f)
    print(f"{n} of {len(book[args.map])} lineups on {args.map} got their burst")
    return 0 if n == len(book[args.map]) else 1


if __name__ == "__main__":
    sys.exit(main())
