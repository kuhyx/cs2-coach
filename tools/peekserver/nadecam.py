"""The landing camera on the review's own three landings (coach.nadecam.REAL), in de_inferno's real geometry.

    .venv/bin/python tools/peekserver/nadecam.py

The nades self-test on de_inferno with only the lineups that landed there (LABELS), and as "cam_probe" landings
REAL (their recorded bursts, flights and first bounces) and the map's book bursts: each must get an eye that a
trace says sees the landing, the white line off the middle of its picture. Prints REAL's rows. Exit 0: all passed.
"""
from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from coach import e2eslot, nadecam, nadedrill, serverdrills
from tools.peekserver import e2e

DRILL, MAP = "nades", "de_inferno"
LABELS = ("A Long Smoke From Mid", "CT & Boost Smoke From Banana", "Half Wall Smoke From Church")
STAGED = [*nadecam.REAL, *nadecam.stage(MAP)]


def stage(tmp: Path, n: int) -> dict:
    (tmp / "nades").mkdir(exist_ok=True)
    spots = [nadedrill.book_spot(MAP, e) for e in nadedrill.load_book()[MAP]]
    nadedrill.spot_file(MAP, tmp / "nades").write_text(json.dumps([s for s in spots if any(x in s["label"] for x in LABELS)]))
    return {"folder": tmp / "nades", "laps": 1, "tries": 2, "every": True, "cam_probe": STAGED}


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    for r in rows:
        if r.get("event") == nadecam.EVENT and r["label"] in [x["label"] for x in nadecam.REAL]:
            print(json.dumps(r))
    return nadecam.checks(rows, STAGED)


def main() -> int:
    sd = serverdrills.DRILLS[DRILL]
    test = dataclasses.replace(sd.selftest, map=MAP, stage=stage, checks=checks)  # type: ignore[type-var]
    with mock.patch.dict(serverdrills.DRILLS, {DRILL: dataclasses.replace(sd, selftest=test)}):
        return e2e.main(["--drill", DRILL])


if __name__ == "__main__":
    sys.exit(e2eslot.refused() or main())   # no build slot held for a wait
