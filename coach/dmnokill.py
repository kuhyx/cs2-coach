"""Rule deathmatch: a map with no kill judges nothing (review 1797840367: map 2, 60 s, 0 kills,
39 first shots, 0 % moving, was marked step_kept, and its shots turned map 1's 48 % moving into
a 27 % session figure).

A map of rules["maps"] (coach.dmmaps) with 0 kills:
  - keeps no step (coach.dmstep.mark: step_kept None, the next target on its side comes from the
    map before it there, coach.dmstep.last skips it too) and no "kept" of its own (coach.dmmaps.score);
  - under "tap" its first shots leave the session's first-shot figures (first(): moving, counter
    of stops, release, W/S and A/D, stop to shot), so its checks, rules["moving_pct"] and the
    strip's running share (coach.dmrun) are over the maps he got a kill on; the strip's last
    shots (coach.dmlast) still see every shot;
  - shows in the review line as "; not judged: 0 kills on map 2" instead of in "maps kept".
"""
from __future__ import annotations

from pathlib import Path

from coach import dmempty, dmmaps, dmshots  # a module: coach.dmmaps imports this one

MIN_KILLS = 1                 # kills on a map: fewer, it judges nothing


def none(m: dict) -> bool:
    """A map with fewer than MIN_KILLS kills (a map without the count is judged as before)."""
    return isinstance(m.get("kills"), int) and m["kills"] < MIN_KILLS


def first(f: dict, maps: list[dict], samples: list[dict], wins: list[dmmaps.Win], logs: list[Path],
          dead: list[tuple[float, float]] | None = None) -> dict:
    """The session's first-shot figures `f` (coach.dmshots.first's, the strip's speed replay) measured again without the
    maps of no kill (dead clicks dropped, coach.dmdead: `f`'s count and "late_t" kept, as its coach.dmempty ones);
    `f` itself when every map had a kill."""
    if not any(none(m) for m in maps):
        return f
    left = [w for g, m in zip(dmmaps.split(samples, wins), maps) if not none(m) for w in g]
    got = dmshots.first(logs, left, samples, [], {}, {}, dead) if left else {}
    return got | {k: f[k] for k in ("dead_clicks", "late_t", *dmempty.KEYS) if k in f}


def line(maps: list[dict]) -> str:
    """The review line's part for the maps (as numbered there) that had no kill, "" when none."""
    n = [str(i) for i, m in enumerate(maps, 1) if none(m)]
    return f"; not judged: 0 kills on map{'s' if len(n) > 1 else ''} {', '.join(n)}" if n else ""
