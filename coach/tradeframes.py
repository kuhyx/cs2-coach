"""The trade drill's review frames, from its cue and his first shot (review 1797606066: 5 of the
12 frames were death cams that showed nothing of his own view, and 2 deaths matched no rep and
showed the rep before's death cam again).

A rep is a TradeDrill row with "traded" (coach.tradedrill), "t" its end, "secs" cue to end, so
it ran [t - secs, t] from the cue. events() gives coach.reviewframes moments inside that window
only, two per rep:
  cue   CUE_AFTER_S after the cue: where his crosshair is as the killer appears (he stands still
        coach.tradedrill.REACT_S)
  shot  his first shot in it (coach.repframes.first: input log, a knife swing skipped); none if
        he fired none
Reps in tiers: 0 a miss with no shot (the cue frame only), 1 a loss with hits (my_hits), 2 the
rest; a rep's frames stay together. Tier 0 takes at most half the FRAMES unless the others leave
more, so the losses he fought in still get theirs; a tier that does not fit is spread over the
session. Never a death: deaths() keeps the deaths inside a rep (for each frame's "death followed"),
the rest are dropped. GAP_S: the cue and the shot, often under 1 s apart, each keep a frame.
"""
from __future__ import annotations

from coach.repframes import _num, first
from coach.reviewframes import FRAMES

CUE_AFTER_S = 0.3   # the killer is up, not yet shooting
DEATH_AFTER_S = 1.0  # GSI posts his death this soon after the rep's end
GAP_S = 0.2          # two moments closer than this share a frame
WHY = ("a miss with no shot", "a loss with hits", "")


def reps(rows: list[dict]) -> list[dict]:
    """The trade reps with their time span."""
    return [r for r in rows if "traded" in r and _num(r.get("t")) and _num(r.get("secs"))]


def tier(r: dict, shot: float | None) -> int:
    if (str(r.get("result")).startswith("missed") or r.get("result") == "no_swing") and shot is None:  # missed_unseen|noshot|late, "missed" before
        return 0
    return 1 if r.get("result") in ("lost", "lost_hit") and (r.get("my_hits") or 0) > 0 else 2


def _moments(r: dict, shot: float | None, t: int) -> list[dict]:
    cue = r["t"] - r["secs"]
    hits = r.get("my_hits")
    what = (f"spot {r.get('spot')} ({r.get('label')}), {r.get('result')}, {hits} hit{'' if hits == 1 else 's'}"
            + (f": {WHY[t]}" if WHY[t] else ""))
    out = [{"u": cue + CUE_AFTER_S, "lead": 0.0, "tier": t,
            "at": f"his crosshair {CUE_AFTER_S} s after the cue, the killer just up, {what}"}]
    if shot is not None:
        out.append({"u": shot, "lead": 0.0, "tier": t, "at": f"his first shot, {shot - cue:.2f} s after the cue, {what}"})
    return out


def _fit(group: list[list[dict]], room: int) -> list[list[dict]]:
    """As many reps as fit in `room` frames, spread evenly over the group if not all do."""
    for k in range(len(group), 0, -1):
        got = [group[int((j + 0.5) * len(group) / k)] for j in range(k)]
        if sum(map(len, got)) <= room:
            return got
    return []


def events(rows: list[dict], firsts: list[tuple[float, str]], guns: list | None = None,
           n: int = FRAMES) -> list[dict]:
    """The moments of a trade session's frames (see the module), at most n, in time order."""
    tiers: list[list[list[dict]]] = [[], [], []]
    for r in reps(rows):
        shot = first(r, firsts, guns)
        t = tier(r, shot)
        tiers[t].append(_moments(r, shot, t))
    rest = sum(len(m) for g in tiers[1:] for m in g)
    got = _fit(tiers[0], max(n // 2, n - rest))
    for g in tiers[1:]:
        got += _fit(g, n - sum(map(len, got)))
    return sorted((m for ms in got for m in ms), key=lambda m: m["u"])


def deaths(rows: list[dict], ts: list | None) -> list | None:
    """His deaths inside a rep (cue to its end, DEATH_AFTER_S for GSI); None if not saved."""
    spans = [(r["t"] - r["secs"], r["t"] + DEATH_AFTER_S) for r in reps(rows)]
    return None if ts is None else [u for u in ts if _num(u) and any(a <= u <= b for a, b in spans)]
