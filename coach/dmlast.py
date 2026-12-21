"""His last few first shots in a Deathmatch, for the strip over CS2 (kuhy, 2026-12-21: "its hard for
me to get anything useful out of it, I propose it holding: last 5 shots while moving percentage and
the last one unit speed, whether I was moving while shooting or not").

The coach reads his key log, not the game's velocity (Valve's servers send none), so the last shot is
named by what his keys did: moving (the key held), still, or stopped (counter-strafed / let go, and
how many ms before the shot)."""
from __future__ import annotations

N = 5  # his last first shots the share is over


def last_shots(shots: list[tuple[float, str]], moved: dict[float, str], stop_at: dict[float, int]) -> dict | None:
    """{"n", "moving_pct", "last": {"class", "key", "ms"}} over his last N first shots ((unix time,
    class) in time order; `moved`: a moving one's key, "ad" or "ws"; `stop_at`: a stopped one's ms
    from its stop to the shot), None: no first shot yet."""
    if not shots:
        return None
    last = shots[-N:]
    u, c = last[-1]
    return {"n": len(last), "moving_pct": round(100 * sum(k == "moving" for _, k in last) / len(last), 1),
            "last": {"class": c, "key": moved.get(u), "ms": stop_at.get(u)}}


def say(last: dict | None) -> str | None:
    """The strip's one sentence: "Last 5: 40 % moving · last shot: moving A/D", None: no shot yet."""
    if not last:
        return None
    s, c = last["last"], last["last"]["class"]
    if c == "moving":
        what = "moving " + {"ad": "A/D", "ws": "W/S"}.get(s["key"], "")
    elif c == "still":
        what = "standing still"
    else:
        what = {"counter": "counter-strafed", "release": "let go"}.get(c, c) + (f" {s['ms']} ms before" if s["ms"] is not None else "")
    return f"Last {last['n']}: {last['moving_pct']:.0f} % moving · last shot: {what.strip()}"
