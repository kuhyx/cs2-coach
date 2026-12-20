"""The xhair drill's "moving" reps: he swung through the head (idea 1797771641-1; review 1797771641: about
35 of 95 reps with a speed reading were still over the gun's accurate speed when his crosshair reached
the head, and won 6 of 35, 17 %, against 22 of 60, 37 %, stopped; spot 15 went 0 for 6 at 111-162 u/s).
Those reps were logged "slow", "lost" or "won_spray", which hid the cause.

The plugin (XhairReplay.Slow.cs) logs "moving_on" on every rep: true when "speed_on" (his speed as his
crosshair first came onto the head) was over "still_limit" and the rep was not a clean win
(coach.xhairscore.clean), else false. Older rows without it get the same from their speed_on.
coach.xhairscore.spots gives each spot's "moving_on" over its last SPOT_LAST reps ({"n", "of", "u_s":
the median speed_on of its moving reps, "say"}); a spot moving in MOVING_MIN or more of them gets the
line "counter-strafe before the edge" there ("say") and in coach.review's facts.
"""
from __future__ import annotations

import statistics
from typing import Callable

MOVING_MIN = 3   # moving on his head in this many of a spot's last 6 reps: the review says so
LINE = "counter-strafe before the edge"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def expected(r: dict, clean: Callable[[dict], bool]) -> bool:
    """Over the gun's accurate speed as his crosshair came onto the head, and no clean win."""
    on, lim = r.get("speed_on"), r.get("still_limit")
    return _num(on) and _num(lim) and on > lim and not clean(r)


def moving(r: dict, clean: Callable[[dict], bool]) -> bool:
    mv = r.get("moving_on")
    return mv if isinstance(mv, bool) else expected(r, clean)


def rate(last: list[dict], clean: Callable[[dict], bool]) -> dict:
    """A spot's last reps: how many were moving on his head, and the median speed of those."""
    mv = [r for r in last if moving(r, clean)]
    speeds = [r["speed_on"] for r in mv if _num(r.get("speed_on"))]
    return {"n": len(mv), "of": len(last), "u_s": round(statistics.median(speeds)) if speeds else None,
            "say": LINE if len(mv) >= MOVING_MIN else None}


def line(score: dict) -> str | None:
    """The review's line for one session's score: the spots moving on his head in MOVING_MIN or more
    of their last reps, or None."""
    bad = [(k, s) for k, s in (score.get("spots") or {}).items() if (s.get("moving_on") or {}).get("say")]
    if not bad:
        return None
    said = ", ".join(f"spot {k} {s.get('label') or ''} ({m['n']}/{m['of']}"
                     + (f", {m['u_s']} u/s" if m.get("u_s") is not None else "") + ")"
                     for k, s in bad if (m := s["moving_on"]))
    return f"moving on his head in {MOVING_MIN}+ of a spot's last reps: {said}: {LINE}"


def facts(h: list[dict], score: Callable[[list[dict]], dict]) -> list[str]:
    """coach.review: the line of each of the last 5 xhair sessions of `h` that has one."""
    return [f"{x.get('date') or ''}: {ln}" for x in h[-5:] if x.get("drill") == "xhair" and (ln := line(score(x.get("rows") or [])))]


def checks(reps: list[dict], clean: Callable[[dict], bool]) -> list[tuple[str, bool]]:
    rs = [r for r in reps if "result" in r]
    name = ("moving_on logged on every rep, true only over the gun's accurate speed on his head and no clean win "
            "(the test bot's crosshair never gets onto his head, so it stays false)")
    return [(name, bool(rs) and all(isinstance(r.get("moving_on"), bool) and r["moving_on"] == expected(r, clean) for r in rs))]
