"""The review's frames of a drill whose rows are duels, taken inside its reps (review 1797601184:
all 12 frames fell 0.49-2.48 s after a rep had ended, shots at dead bots, a no-scoped AWP and 4
knife swings, and none showed a real duel).

A rep is a row with "won" (a duel: peeks, strafe, xhair; trade rows have none: coach.tradeframes), its unix "t" (the rep's end)
and "secs" (its length): [t - secs, t]. events() gives coach.reviewframes moments, one per rep at
his first shot in it (from the input log, the first one whose gun, from GSI, is no knife; the
frame LEAD_S before it when he moved, his strafe key still down), in tiers:
  0  his first shot was moving (the plugin's "stop": "moving", PeekReplay.Stop.cs)
  1  a loss where he fired
  2  a body-first win ("head_first": false)
Other reps take no frame. Under MIN frames, deaths at his most-lost spot (the most lost reps; a
loss's t is his death) fill up to it, its reps without a frame first: never shots outside reps,
and no frames spread over the video (frames(spread=False)). None: no such rows (a drill without
duels keeps reviewframes.events).

A row with "first_shot_t" (PeekReplay: seconds into the rep) names that shot itself (review
1798832836: 2 of 9 stills showed an earlier press, one 2.16 s before it): the frame is at
t - secs + first_shot_t, labelled by the log's press within PRESS_S of it, else by the row's "stop".
"""
from __future__ import annotations

from collections import Counter

from coach.reviewframes import DEATH_LEAD_S, LEAD_S

MIN = 4
PRESS_S = 0.15        # on 2027-01-01 15 of 17 presses were 0.01-0.11 s before the logged shot, 2 over 0.3 s
KNIFE = ("knife", "bayonet")
WHY = ("moving", "a loss", "a body-first win")


def _num(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def reps(rows: list[dict]) -> list[dict]:
    """The rows that are duels with their time span."""
    return [r for r in rows if "won" in r and _num(r.get("t")) and _num(r.get("secs"))]


def _knife(u: float, guns: list | None) -> bool:
    held = [g for t, g in guns or [] if t <= u]
    return bool(held) and any(k in str(held[-1]) for k in KNIFE)


def first(r: dict, firsts: list[tuple[float, str]], guns: list | None) -> float | None:
    """The unix time of his first shot in rep r, a knife swing skipped; None if he fired none."""
    return next((u for u, _ in firsts if r["t"] - r["secs"] <= u <= r["t"] and not _knife(u, guns)), None)


def logged(r: dict, firsts: list[tuple[float, str]]) -> dict | None:
    """The rep's own first shot: {"u": its unix time, "press": the log's press at it or None,
    "stop", "stop_ms": the row's}; None for a row without "first_shot_t"."""
    if not _num(r.get("first_shot_t")):
        return None
    u = r["t"] - r["secs"] + r["first_shot_t"]
    press = min((f for f, _ in firsts if abs(f - u) <= PRESS_S), key=lambda f: abs(f - u), default=None)
    return {"u": u, "press": press, "stop": r.get("stop"), "stop_ms": r.get("stop_ms")}


def tier(r: dict) -> int | None:
    if r.get("stop") == "moving":
        return 0
    return 1 if r["won"] is False else 2 if r["won"] and r.get("head_first") is False else None


def _what(r: dict) -> str:
    return f"spot {r.get('spot')} ({r.get('label')}), {r.get('result')}"


def events(rows: list[dict], firsts: list[tuple[float, str]], guns: list | None = None) -> list[dict] | None:
    """The moments of a duel drill's frames (see the module); None if its rows are no duels."""
    rs = reps(rows)
    if not rs:
        return None
    out, framed = [], set()
    for k, r in enumerate(rs):
        own, t = logged(r, firsts), tier(r)
        u = own["u"] if own else first(r, firsts, guns)
        if u is not None and t is not None:
            framed.add(k)
            out.append({"u": u, "lead": LEAD_S if t == 0 else 0.0, "tier": t,
                        "at": f"his first shot, {WHY[t]}: {_what(r)}"} | ({"logged": own} if own else {}))
    lost = Counter((r.get("map"), r.get("spot")) for r in rs if r["won"] is False)
    if len(out) < MIN and lost:
        (spot, n), = lost.most_common(1)
        at = sorted((k for k, r in enumerate(rs) if r["won"] is False and (r.get("map"), r.get("spot")) == spot),
                    key=lambda k: k in framed)
        out += [{"u": float(rs[k]["t"]), "lead": DEATH_LEAD_S, "tier": 3,
                 "at": f"his death at his most-lost spot ({n} losses): {_what(rs[k])}"} for k in at[:MIN - len(out)]]
    return out
