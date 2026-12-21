"""His last few first shots in a Deathmatch, for the strip over CS2 (kuhy, 2026-12-21: "its hard for
me to get anything useful out of it, I propose it holding: last 5 shots while moving percentage and
the last one unit speed, whether I was moving while shooting or not").

The coach reads his key log, not the game's velocity (Valve's servers send none), so the last shot is
named by what his keys did: moving (the key held), still, or stopped (counter-strafed / let go, and
how many ms before the shot)."""
from __future__ import annotations

N = 5  # his last first shots the share is over
LET_GO_OK = 150  # ms: a let-go stop this long before the shot is right, shorter "~" (kuhy, 2026-12-21: "over 150ms should be a pass, less than that should be a ~")
GOOD = ("still", "counter")  # a first shot taken right (kuhy, 2026-12-21: a check mark or an X on the last shot)


class Live:
    """His first shots as his keys and buttons arrive (coach.inputlive), no log between: feed() each
    (X time ms, kind, code) and a first shot returns the strip's sentence at once. The same rules
    as coach.inputs.analyze_log: a first shot is a click 500 ms after the last, "moving" while a move
    key is held (or let go under 80 ms before), a counter-strafe when the opposite key was tapped
    within 120 ms of the release, "release" for a let-go stop, "still" for neither."""
    MOVE = {"w": "s", "s": "w", "a": "d", "d": "a"}
    GAP, RECENT, COUNTER, SLIDE = 500, 300, 120, 80

    def __init__(self) -> None:
        self.down: dict[str, int] = {}
        self.released: dict[str, int] = {}
        self.pressed: dict[str, int] = {}
        self.shot = -10**9
        self.shots: list[tuple[float, str]] = []
        self.moved: dict[float, str] = {}
        self.stop: dict[float, int] = {}

    def feed(self, t: int, kind: str, code: str) -> str | None:
        if kind == "k+" and code in self.MOVE:
            self.down[code] = self.pressed[code] = t
        elif kind == "k-" and code in self.MOVE:
            self.down.pop(code, None)
            self.released[code] = t
        elif kind == "b+" and code == "1":
            first, self.shot = t - self.shot > self.GAP, t
            if first:
                self.shots.append((t, self.classify(t)))
                return say(last_shots(self.shots, self.moved, self.stop))
        return None

    def classify(self, t: int) -> str:
        if held := [k for k in self.down if self.MOVE[k] not in self.down]:
            self.moved[t] = "ad" if set(held) & {"a", "d"} else "ws"
            return "moving"
        if not (recent := [k for k, r in self.released.items() if t - r <= self.RECENT]):
            return "still"
        pairs = [k for k in recent if self.MOVE[k] in self.pressed and abs(self.pressed[self.MOVE[k]] - self.released[k]) <= self.COUNTER]
        if pairs:
            self.stop[t] = t - self.released.get(self.MOVE[pairs[0]], self.released[pairs[0]])
            return "counter"
        k = max(recent, key=self.released.__getitem__)
        self.stop[t] = t - self.released[k]
        if self.stop[t] < self.SLIDE:
            self.moved[t] = "ad" if k in "ad" else "ws"
            return "moving"
        return "release"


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
    mark = "✓" if c in GOOD or (c == "release" and (s["ms"] or 0) >= LET_GO_OK) else "~" if c == "release" and s["ms"] else "✗"
    return f"Last {last['n']}: {last['moving_pct']:.0f} % moving · last shot: {mark} {what.strip()}"
