"""Rule deathmatch: the first shot that opened the fight each kill came from (coach.dmdrill
re-exports gun_kills).

Each rise of the GSI kill counter is a kill at that post's time (GSI posts within half a
second of it). Its opening is the last first shot (coach.inputs: still, counter, release or
moving) before it, if that shot was at most OPENING_S before the kill or mouse1 was still in
use then (a fight of taps or a burst opened by it: his click chains run 0.76 s at the median
and 21 % of them past 1.5 s, DM 12-18). A kill with neither came with no shot of his ("none").

Under "tap" a kill counts only opened STOPPED, still or counter-strafed (review 1797520982:
release stops passed and the score read 36.6 while he shot more and more on the move); the
rest is lost by its opening (LOST, rules["lost"]). With no first shot logged in the whole
session (no input log) nothing is judged: every kill counts ("?").

A kill's gun is the one in his hands in its post, or, in a post with none (his death or a
switch: review 1797522104, 2 of 31 kills went to "?"), the last gun his own posts showed in the
GUN_RECALL_S before it; "?" only with none in that time. A post naming the medi-shot counts as one
with none: it kills nothing, and he draws it right after a kill, before that kill's late post
(idea 1798638284-2: an AK kill at video 626.5 went to the medi-shot and was lost).
"""
from __future__ import annotations

import bisect

from coach.session_math import on_live

OPENING_S = 1.5               # s from the opening first shot (or his last click) to the kill
STOPPED = ("still", "counter")  # under "tap": the kill counts
MOVING = "moving first shot"  # rules["lost"]: tap kills opened on the move
LOST = {"moving": MOVING, "release": "let go, no counter-tap", "none": f"no shot within {OPENING_S} s"}
GUN_RECALL_S = 2.0            # s back a post with no gun looks for the last one in his hands
# rules["lost"] keys that are no gun; "released stop (slid)" is "release"'s name in old sessions
RULE_LOST = ("not headshots", "released stop (slid)", *LOST.values())


def spans(clicks: list[tuple[float, str, str]]) -> list[tuple[float, float | None]]:
    """(down, up) of each mouse1 hold, in time order; up None: still held at the end."""
    out: list[tuple[float, float | None]] = []
    for t, kind, code in sorted(clicks):
        if code != "1":
            continue
        if kind == "b+":
            out.append((t, None))
        elif out and out[-1][1] is None:
            out[-1] = (out[-1][0], t)
    return out


def opening(t: float, shots: list[tuple[float, str]], ts: list[float],
            held: list[tuple[float, float | None]], downs: list[float]) -> str:
    """The class of the first shot that opened the fight of a kill at `t`, "none" if none
    did, "?" with no first shot logged (`ts`: the shots' times; `downs`: the holds' starts)."""
    if not shots:
        return "?"
    i = bisect.bisect_right(ts, t)
    if not i:
        return "none"
    j = bisect.bisect_right(downs, t)
    firing = bool(j) and (held[j - 1][1] is None or held[j - 1][1] >= t - OPENING_S)
    return shots[i - 1][1] if t - ts[i - 1] <= OPENING_S or firing else "none"


def gun_kills(a: dict, samples: list[dict], shots: list[tuple[float, str]] | None = None,
              clicks: list[tuple[float, str, str]] | None = None) -> dict[str, list]:
    """{gun: [kills, headshot kills, {opening: kills}]} in DM: each rise of the GSI counters
    goes to the gun in his hands in that post (none or the medi-shot: the last one within GUN_RECALL_S),
    and to the opening of its fight (opening();
    `shots`: (unix time, class) in time order; `clicks`: (unix time, kind, code))."""
    out: dict[str, list] = {}
    prev: tuple[int, int] | None = None
    shots = shots or []
    ts = [t for t, _ in shots]
    held = spans(clicks or [])
    downs = [d for d, _ in held]
    last: tuple[float, str] | None = None  # (time, gun) of his last post with a gun
    for s in samples:
        k, h = s.get("kills"), s.get("rhs")
        hand = None if "healthshot" in (s.get("gun") or "") else s.get("gun")
        gun = hand or (last[1] if last and s["t"] - last[0] <= GUN_RECALL_S else None)
        if s.get("me") and hand:
            last = (s["t"], hand)
        if not s.get("me") or not on_live(a, s) or not isinstance(k, int):
            prev = None
            continue
        h = h if isinstance(h, int) else 0
        if prev is not None and k > prev[0]:
            c = out.setdefault(str(gun or "?"), [0, 0, {}])
            c[0] += k - prev[0]
            c[1] += max(0, h - prev[1])
            how = opening(s["t"], shots, ts, held, downs)
            c[2][how] = c[2].get(how, 0) + k - prev[0]
        prev = (k, h)
    return out


def counted(own: list[list]) -> int:
    """His-gun kills that count under "tap": opened STOPPED, or not judged."""
    return sum(n for _, _, by in own for how, n in by.items() if how not in LOST)


def lost(own: list[list]) -> dict[str, int]:
    """His-gun kills "tap" took away, by opening (LOST's names), the moving ones first."""
    out = {name: sum(by.get(how, 0) for _, _, by in own) for how, name in LOST.items()}
    return {name: n for name, n in out.items() if n}
