"""Utility drill: the spots in order of how far behind his match throw he is.

Review 1797520807: on first throws he was worse than his own match throw on 3 of 5 spots
(Palace Alley 3.6 -> 0.8 s, Back Alley 0.8 -> 0.3, A site 3 -> 0) and level or better on 2;
the rotation should spend its time where he is losing. The gap of a spot is its match number
less the last drill value there: what his last throw did to the bots ("hit", his own
blindness not taken off, as the HUD shows it against "match:"), shown (F8) throws not
counted. order() serves the spots never thrown first (the test of them is to come), then the
largest gap first. Behind the match: his match throw was useful (match >= need) and his last
throw there did under LEVEL of it (Shop 4.8 -> 4.7 is level; Back Alley's 0.8 s match
throw was no useful flash to beat). The plugin (Model.cs Tally) keeps the gap live: each
lap serves a spot behind the match twice (the second visit at the end of the lap, gone
once he beats it), and the laps after the first sort the spots not cleared by the gap
(the wasted first throws still first). Rows add "again": the lap's second visit.
"""
from __future__ import annotations

import json
from pathlib import Path

LEVEL = 0.1   # under the match by more than this share of it: behind (plugin Tally.Level)


def key(label: object, match: object) -> tuple:
    """A spot across sessions: two spots of a map may share a label, not with the same match number."""
    return label, round(float(match or 0), 1)


def past_rows(mp: str, f: Path | None = None) -> list[dict]:
    """The plugin's throws on `mp` so far (its results.jsonl keeps every session's)."""
    if f is None:
        from coach import serverdrills   # serverdrills imports utildrill, which imports this module
        f = serverdrills.folder("util") / "results.jsonl"
    try:
        lines = f.read_text().splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("map") == mp and isinstance(r.get("hit"), (int, float)):
            out.append(r)
    return out


def last(spots: list[dict], rows: list[dict]) -> list[dict]:
    """Each spot with "last": what his last throw there did (None: never thrown)."""
    seen: dict[tuple, float] = {}
    for r in rows:
        if not r.get("shown"):
            seen[key(r.get("label"), r.get("match"))] = float(r["hit"])
    return [s | {"last": seen.get(key(s.get("label"), s.get("match")))} for s in spots]


def gap(s: dict) -> float:
    return float(s.get("match") or 0) - float(s.get("last") or 0)


def behind(match: float, need: float, hit: float | None) -> bool:
    """His match throw was useful and `hit` (None: not thrown yet) under it by more than LEVEL."""
    return hit is not None and match > 0 and match >= need and hit < match * (1 - LEVEL)


def order(spots: list[dict]) -> list[dict]:
    """Never thrown first (in their order), then by gap, largest first."""
    return sorted(spots, key=lambda s: (s.get("last") is not None, -gap(s) if s.get("last") is not None else 0))


def served(throws: list[dict]) -> bool:
    """Each lap served a spot again (its second visit, "again") exactly when his throw before
    it left the spot behind the match, and at least one spot came again."""
    hit: dict[object, float | None] = {}
    for i, r in enumerate(throws):
        if not r.get("shown"):
            hit[r.get("spot")] = r.get("hit")
        if (i + 1 < len(throws) and (throws[i + 1].get("try") or 1) > 1) or r.get("again"):
            continue   # not the visit's last throw, or the second visit (no third)
        came = any(x.get("spot") == r.get("spot") and x.get("again") and x.get("lap") == r.get("lap") for x in throws[i + 1:])
        if came != behind(r.get("match") or 0, r.get("need") or 0, hit.get(r.get("spot"))):
            return False
    return any(r.get("again") for r in throws)
