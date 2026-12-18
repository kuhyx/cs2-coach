"""Rule deathmatch, live: what he has to do now, for the lock's strip (cs2-guard's _strip shows
the live "hint"). In the menu: queue. On the map: the rule he is breaking right now.

Under "tap" that includes his last RECENT_N (15) first shots (review 1797514568: 26.2 % of his
first shots were on the move and he only learned it after 11.6 minutes, too late to correct).
coach.dmdrill.judge puts their shares in rules["recent"] (recent()); hint() takes them through
coach.dmwarn.held (a look every 30 s, a sound as it comes on, review 1797520982), warning()
says them: above WARN_PCT moving "STOP before click", above WHY_PCT also his counter-strafe
share, so he sees whether he shoots on the move (few counters) or slides out of a stop.
Before it, from his 10th first shot, the session's running moving share, and a bell on each
moving first shot (coach.dmrun, review 1797522104). First of all "Not your gun: buy AK/M4A1-S"
while an off-list primary is in his hands, from spawn, before any kill is lost (coach.dmoffgun). After them "Video not recording" when the session's video stopped growing (coach.dmvideo), and
"Demo not recording: press Scroll Lock" when his CS2 has no demo of the map (coach.dmdemo).
On the map under "tap", from his first spawn, the map's own moving target, "Map 2 target: ≤ 25 % moving · now 31 %" (coach.dmstep).
Between maps of a block short of its minutes: queued again, "Queue now · Map 5/9 · 44/72 min" (coach.dmblock),
then his kill rate per opening, "Kill rate: counter 31 %, release 18 %, moving 12 %" (coach.dmrate).
"""
from __future__ import annotations

import time

from coach import dmblock, dmdemo, dmoffgun, dmqueue, dmrate, dmrun, dmstep, dmvideo, dmwarn
from coach.dmopen import RULE_LOST  # rules["lost"] keys that are no gun
from coach.dmwarn import RECENT_N, WARN_PCT  # his last first shots, % moving among them: warn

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
    now = now or time.time()
    if not ev.get("seen_map"):
        if now - a["started"] >= NO_QUEUE_S:
            return NO_QUEUE
        return {"trying": QUEUEING, "queued": SEARCHING}.get(dmqueue.state(a["started"]) or "", QUEUE)
    rules = ev.get("rules") or {}
    if a.get("stage") == "score":  # over: no more looks, nor sounds
        return warning(rules | {"recent": None})
    demo = dmdemo.follow(a, ev, now)  # a POV demo of each map, started, stopped, checked (coach.dmdemo)
    if gap := dmblock.watch(a, ev, now):  # back in the menu, short of his minutes: queued again
        waited, st, say = gap
        q = {"trying": QUEUEING, "queued": SEARCHING}.get(st or "", QUEUE)
        rate = f" · {r}" if (r := dmrate.live(rules)) else ""  # his kills per opening so far (coach.dmrate)
        return f"{QUEUE if waited >= dmblock.NUDGE_S[0] and st != 'queued' else q} · {say}{rate}"
    dmrun.bell(a["started"], rules.get("moving_n"))  # a bell on each moving first shot (coach.dmrun)
    step = dmstep.live(rules) if ev.get("on_map") else None  # the map's moving target (coach.dmstep)
    say = (dmoffgun.warn(rules, now), step, warning(rules | {"recent": dmwarn.held(a["started"], rules.get("recent"), now)}),
           dmvideo.look(a["started"], now), demo)  # his video growing, checked from the start (coach.dmvideo)
    return " · ".join(w for w in say if w) or None


def warning(rules: dict) -> str | None:
    """In DM: the rule he is breaking right now (pick 1797510961-4: 80 % of kills must be with
    his guns and he only found out afterwards). Off-list gun kills, sprays past the burst, then
    (under "tap") too many of his last first shots on the move."""
    say = []
    if lost := {g: k for g, k in (rules.get("lost") or {}).items() if g not in RULE_LOST}:
        guns = ", ".join(g.removeprefix("weapon_") for g in lost)
        this = f"; this session: {g.removeprefix('weapon_')}" if (g := rules.get("gun")) else ""  # coach.dmgun
        say.append(f"Not your gun ({guns}{this}): {sum(lost.values())} kills not counted")
    if any(c.get("ok") is False and c.get("what", "").startswith("bursts") for c in rules.get("checks") or []):
        say.append("Spray past 5 bullets: tap or burst")
    if run := dmrun.running(rules):  # the session's moving share from his 10th first shot
        say.append(run)
    if (mv := (rules.get("recent") or {}).get("moving_pct")) is not None and mv > WARN_PCT:
        why = f" (counter-strafed {rules['recent']['counter_pct']:.0f} %)" if mv > WHY_PCT else ""
        say.append(f"STOP before click: last {RECENT_N} moving {mv:.0f} %{why}")
    return " · ".join(say) or None
