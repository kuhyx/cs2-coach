"""CLI for the lock (cs2-guard): python -m coach.practice --install-gsi | --start DRILL [--day DAY] | --live | --abort [--why WHY]

Prints JSON; exit 3 with {"error", "detail"} when refused. DRILL may be "match"
(a Premier match: CS2 opens to the menu, the session counts once in a match).
"""
from __future__ import annotations

import argparse
import json

from coach import practice


def main() -> None:
    ap = argparse.ArgumentParser(prog="coach.practice")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--install-gsi", action="store_true")
    g.add_argument("--start", metavar="DRILL")
    g.add_argument("--live", action="store_true")
    g.add_argument("--abort", action="store_true")
    ap.add_argument("--day", help="with --start: a later plan day the session is for (YYYY-MM-DD)")
    ap.add_argument("--why", default="", help="with --abort: the lock's reason, kept on the history row")
    a = ap.parse_args()
    if a.install_gsi:
        p = practice.install_gsi()
        print(f"GSI cfg: {p}" if p else "CS2 not installed yet")
        return
    try:
        out = practice.start(a.start, a.day) if a.start else practice.live() if a.live else practice.abort(why=a.why)
    except practice.PracticeError as e:
        print(json.dumps({"error": e.code, "detail": e.detail}))
        raise SystemExit(3) from None
    print(json.dumps(out))
