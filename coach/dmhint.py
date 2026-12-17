"""Rule deathmatch, live: what he has to do now, for the lock's strip (cs2-guard's _strip shows
the live "hint"). In the menu: queue. On the map: the rule he is breaking right now.

Under "tap" that includes his last RECENT_N first shots (review 1797514568: 26.2 % of his first
shots were on the move and he only learned it after 11.6 minutes, too late to correct).
coach.dmdrill.judge puts their shares in rules["recent"] (recent()), warning() reads them:
above WARN_PCT moving it says so, above WHY_PCT also his counter-strafe share, so he sees
whether he shoots on the move (few counters) or slides out of a stop (counters, still moving).
"""
from __future__ import annotations

import time

from coach import dmqueue
from coach.report import TARGETS

MOVING = "moving first shot"  # rules["lost"]: tap kills opened on the move
RECENT_N = 20                 # his last first shots the live warning looks at
WARN_PCT = TARGETS["moving_first_shots_pct"][0]  # % moving among them: warn
WHY_PCT = 25.0                # % moving: show his counter-strafe share as well

QUEUE = "Queue now in CS2: PLAY > Deathmatch"
QUEUEING = "Queueing Deathmatch for you"
SEARCHING = "Searching for a Deathmatch: CS2 joins by itself"
NO_QUEUE_S = 180  # still in the menu: offer a drill that opens on a map
NO_QUEUE = "No DM yet: queue, or abort and start Strafe"


def recent(shots: list[tuple[float, str]]) -> dict | None:
    """{"n", "moving_pct", "counter_pct"} over his last RECENT_N first shots ((unix time, class),
    in time order); fewer than RECENT_N so far: None (too few to judge)."""
    last = [c for _, c in shots[-RECENT_N:]]
    if len(last) < RECENT_N:
        return None
    pct = {c: round(100 * last.count(c) / len(last), 1) for c in ("moving", "counter")}
    return {"n": len(last), "moving_pct": pct["moving"], "counter_pct": pct["counter"]}


def hint(a: dict, ev: dict, now: float | None = None) -> str | None:
    """What he has to do now (the lock's strip and the app show it), None: nothing. DM starts
    CS2 in the menu and he queues himself; with nothing saying so he took the menu for a map
    that failed to load (kuhy, 2026-12-17: "clicked start but it failed to load the map")."""
    if a.get("drill") != "dm":
        return None
    if not ev.get("seen_map"):
        if (now or time.time()) - a["started"] >= NO_QUEUE_S:
            return NO_QUEUE
        return {"trying": QUEUEING, "queued": SEARCHING}.get(dmqueue.state(a["started"]) or "", QUEUE)
    return warning(ev.get("rules") or {})


def warning(rules: dict) -> str | None:
    """In DM: the rule he is breaking right now (pick 1797510961-4: 80 % of kills must be with
    his guns and he only found out afterwards). Off-list gun kills, sprays past the burst, then
    (under "tap") too many of his last first shots on the move."""
    say = []
    if lost := {g: k for g, k in (rules.get("lost") or {}).items() if g not in ("not headshots", MOVING)}:
        guns = ", ".join(g.removeprefix("weapon_") for g in lost)
        say.append(f"Not your gun ({guns}): {sum(lost.values())} kills not counted")
    if any(c.get("ok") is False and c.get("what", "").startswith("bursts") for c in rules.get("checks") or []):
        say.append("Spray past 5 bullets: tap or burst")
    if (mv := (rules.get("recent") or {}).get("moving_pct")) is not None and mv > WARN_PCT:
        why = f" (counter-strafed {rules['recent']['counter_pct']:.0f} %)" if mv > WHY_PCT else ""
        say.append(f"Moving first shots {mv:.0f} %: tap the opposite key, then click{why}")
    return " · ".join(say) or None
