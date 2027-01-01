"""Rule deathmatch: the review's stills of his long sprays (idea 1798833068-3: sprays broke a
map and won 16 of 55 kills, but no still was picked for one, and the distance they were fired at
shows only in the picture).

events() gives coach.reviewframes a moment of kind "spray" at the press of each mouse1 hold of
dmbursts.SPRAY_MS or more with a gun that fires while held: on the map, alive, in CS2, not on the
scoreboard. A death ends the hold there. Its "at" line has the hold, about how many bullets it
fired, and whether a kill followed; "won" picks the two stills (one True, one False).

A kill followed as coach.dmholds matches them: GSI's post after the press and before the next
one, at most reviewframes.AFTER_S past the release. "won" is None without kills_t.
"""
from __future__ import annotations

from pathlib import Path

from coach import dmboard, dmbursts, inputs
from coach.reviewframes import AFTER_S

SAYS = {True: ": a kill followed", False: ": no kill followed", None: ""}


def _clicks(rec: dict, logs: list[Path]) -> list[tuple[float, str, str]]:
    """The session's mouse1 presses and releases, scoreboard presses renamed (coach.dmboard)."""
    got = [(t, k, c) for t, k, c in inputs.input_events(logs, rec["started"], rec["ended"])
           if k in ("b+", "b-") and c == "1"]
    return dmboard.mark(logs, got)


def _holds(clicks: list[tuple[float, str, str]]) -> list[tuple[float, float, float]]:
    """(press, release, the next press or inf) of each shot's hold; one never let go has none."""
    downs = [t for t, k, c in clicks if k == "b+" and c == "1"]
    ups = [t for t, k, _ in clicks if k == "b-"]
    out = []
    for i, d in enumerate(downs):
        after = downs[i + 1] if i + 1 < len(downs) else float("inf")
        up = next((u for u in ups if d <= u <= after), None)
        if up is not None:
            out.append((d, up, after))
    return out


def events(rec: dict, logs: list[Path]) -> list[dict]:
    """The spray moments of a DM session record (see the module); [] without its key log."""
    if not logs:
        return []
    ev = rec.get("evidence") or {}
    rules = ev.get("rules") or {}
    wins, kills, guns = ev.get("wins"), ev.get("kills_t"), ev.get("guns_t") or []
    off = [*(rules.get("dead_t") or []), *(rules.get("away_t") or [])]
    out = []
    for down, up, after in _holds(_clicks(rec, logs)):
        if (isinstance(wins, list) and not any(a <= down <= b for a, b in wins)) or any(a <= down < b for a, b in off):
            continue
        up = min([up, *(a for a, _ in rules.get("dead_t") or [] if down < a)])
        gun = next((g for t, g in reversed(guns) if t <= down), None)
        ms = round(1000 * (up - down))
        if not dmbursts.spray(gun, ms):
            continue
        won = None if kills is None else any(down < k < after and k <= up + AFTER_S for k in kills)
        out.append({"u": down, "lead": 0.0, "tier": 0, "kind": "spray", "won": won,
                    "at": f"a spray starts (mouse1 held {ms} ms, about {dmbursts.bullets(gun, ms)} bullets){SAYS[won]}"})
    return out
