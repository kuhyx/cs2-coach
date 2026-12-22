"""The lineups drill's self-test checks on NadeDrill's Picture.cs (coach.nadetest): a counted
(or a retest's) miss's picture before the next throw."""
from __future__ import annotations

import itertools


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """Picture.cs's: a counted (or retest's, Retest.cs) miss's picture before the next throw."""
    after = [b for a, b in itertools.pairwise(rows)
             if (a.get("first") and not a.get("suspect") or a.get("retest")) and not a.get("shown") and not a["landed"]
             and a.get("help_level") != "fade"]   # a near miss: no picture (coach.nadehelp)
    return [("after a counted miss its picture held his view on the exact angles: the next row's pictured, no other's",
             bool(after) and all(isinstance(b.get("pictured"), (int, float)) and b["pictured"] >= 0 for b in after)
             and sum(r.get("pictured") is not None for r in rows) == len(after))]
