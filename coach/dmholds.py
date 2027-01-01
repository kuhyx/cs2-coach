"""Rule deathmatch: what his mouse1 holds win, by how long he held (review 1798641538: 29 sprays
used about 270 of 600 bullets in the session where headshot kills fell from a 55.6 % baseline to
33.3 %, and nothing said whether those sprays won kills or caused the drop).

judge() keeps rules["kills_by_hold"]: {"taps" | "bursts" | "sprays": [kills, headshot kills],
"unmatched": kills}, over the kills of the guns that count (his guns, coach.dmside), so knife,
grenade and off-list kills posted with that gun in hand are in none. Taps are held under TAP_MS,
sprays are dmbursts.spray (SPRAY_MS or more: the burst check's long bursts and the strip's
"SPRAY"), bursts between; a semi-auto hold is one shot, so a tap.

Which kills match is coach.dmopen.opening's answer, the one the score's "not matched" uses, so the
two parts of a review line never disagree. A matched kill goes to the last hold pressed at or
before its GSI post (dmopen's windows: still held, just ended, or his last chain), a press on the
death screen left out. The post can be half a second late, so a new click inside that half second
takes the kill from the hold before it.

rules["kills_by_open_hold"] crosses the same matched kills by how their fight was opened (idea
1798833806-2: kills opened on the move and kills won by long holds were two separate counts, so
nothing said whether the spray was rescuing a bad first bullet): {opening: {class: [kills,
headshot kills]}}, only the pairs with a kill.

Both {} with no first shot logged (no input log) or no kill. Shown in the review line (line())
and the between-maps line on his console (live()), never on the strip or the HUD, never scored.
"""
from __future__ import annotations

import bisect

from coach import dmbursts
from coach.dmopen import UNMATCHED, gun_kills, spans
from coach.dmside import Plan

TAP_MS = 200                  # held under this: a tap (1 or 2 rifle bullets)
CLASSES = ("taps", "bursts", "sprays")
OPENINGS = ("still", "counter", "release", "moving")  # coach.inputs' first shots


def _class(gun: str, down: float, up: float | None, t: float) -> str:
    """A hold's class; one still held when the log ends counts up to the kill's post."""
    ms = round(1000 * ((t if up is None else up) - down))
    if not dmbursts.fires_held(gun) or ms < TAP_MS:
        return "taps"
    return "sprays" if dmbursts.spray(gun, ms) else "bursts"


def _counts(sp: Plan, t: float, gun: str) -> bool:
    """`gun` counts on the map of time `t`: one of his, and of his side there."""
    ok = next((m for lo, hi, sd, m in sp.maps if sd and lo <= t <= hi), sp.mine)
    return gun in sp.mine and gun in ok


def keep(sp: Plan, a: dict, samples: list[dict], shots: list[tuple[float, str]],
         clicks: list[tuple[float, str, str]], dead: list[tuple[float, float]]) -> dict:
    """{"kills_by_hold", "kills_by_open_hold": the module doc's}."""
    kills: list[tuple] = []
    gun_kills(a, samples, shots, clicks, kills)
    held = [(d, u) for d, u in spans(clicks) if not any(lo <= d < hi for lo, hi in dead)]
    downs = [d for d, _ in held]
    out = {c: [0, 0] for c in CLASSES} | {"unmatched": 0}
    cross: dict[str, dict[str, list[int]]] = {}
    for t, gun, n, hs, how in kills:
        if how == "?" or not _counts(sp, t, gun):
            continue
        i = bisect.bisect_right(downs, t)
        if how == UNMATCHED or not i:
            out["unmatched"] += n
            continue
        cls = _class(gun, *held[i - 1], t)
        for c in (out[cls], cross.setdefault(how, {}).setdefault(cls, [0, 0])):
            c[0] += n
            c[1] += hs
    return {"kills_by_hold": out if out["unmatched"] or any(out[c][0] for c in CLASSES) else {},
            "kills_by_open_hold": cross}


def _parts(by: dict) -> str:
    return ", ".join(f"{c} {by[c][0]} ({by[c][1]})" for c in CLASSES)


def line(rules: dict) -> str:
    """"; kills (headshots) by mouse1 hold: taps 5 (3), bursts 9 (4), sprays 7 (1), 3 not
    matched", "" with none or before rules had them."""
    if not (by := rules.get("kills_by_hold")):
        return ""
    missed = f", {n} not matched" if (n := by["unmatched"]) else ""
    return f"; kills (headshots) by mouse1 hold: {_parts(by)}{missed}{_crossed(rules)}"


def _crossed(rules: dict) -> str:
    """"; by opening and hold: still + tap 5 (3), moving + spray 14 (2)", "" with no matched
    kill or before rules had them."""
    by = rules.get("kills_by_open_hold") or {}
    cells = [f"{o} + {c[:-1]} {by[o][c][0]} ({by[o][c][1]})"
             for o in OPENINGS if o in by for c in CLASSES if c in by[o]]
    return f"; by opening and hold: {', '.join(cells)}" if cells else ""


def live(rules: dict) -> str:
    """The between-maps console line's part, " · Kills (headshots) by mouse1 hold: ...", "" with none."""
    return f" · {s[2].upper()}{s[3:]}" if (s := line(rules)) else ""
