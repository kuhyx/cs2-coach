"""Rule deathmatch, live: what he has to do now, for the lock's strip (cs2-guard's _strip shows
the live "hint"). In the menu: queue. On the map: the rule he is breaking right now.

Under "tap" that includes his last RECENT_N (20) first shots (review 1797514568: 26.2 % of his
first shots were on the move and he only learned it after 11.6 minutes, too late to correct).
coach.dmdrill.judge puts their shares and dominant fault in rules["recent"] (recent()); hint()
takes them through coach.dmwarn.held (a look every 30 s, a sound as it comes on, review 1797520982),
warning() names the fault with its fix, "Let-go stops 9/20: TAP the other key, then click"
(coach.dmfault, review 1797584299: it said "STOP before click: last 15 moving N %").
Before it, from his 10th first shot, the session's running moving share, and a bell on each
moving first shot (coach.dmrun, review 1797522104); on the map the map's target line has its
own "now" instead (fewer lines on the strip). First of all "Not your gun: buy AK/M4A1-S"
while an off-list primary is in his hands, from spawn, before any kill is lost (coach.dmoffgun). After them "Video not recording" when the session's video stopped growing (coach.dmvideo), and
"Demo not recording: press Scroll Lock" when his CS2 has no demo of the map (coach.dmdemo).
On the map under "tap", from his first spawn, the map's own moving target, "Map 2 target: ≤ 25 % moving · now 31 %" (coach.dmstep).
Between maps of a block short of its minutes: queued again, "Queue now · Map 5/9 · 44/72 min" (coach.dmblock),
then his kill rate per opening, "Kill rate: counter 31 %, release 18 %, moving 12 %" (coach.dmrate).
"""
from __future__ import annotations

import time

from coach import dmblock, dmdemo, dmfault, dmoffgun, dmqueue, dmrate, dmrun, dmstep, dmvideo, dmwarn, matchqueue, rmspawn
from coach.dmopen import RULE_LOST  # rules["lost"] keys that are no gun
from coach.dmwarn import RECENT_N  # his last first shots the warning looks at

QUEUE = "Queue now in CS2: PLAY > Deathmatch"
QUEUEING = "Queueing Deathmatch for you"
SEARCHING = "Searching for a Deathmatch: CS2 joins by itself"
NO_QUEUE_S = 180  # still in the menu: offer a drill that opens on a map
NO_QUEUE = "No DM yet: queue, or abort and start Strafe"


def recent(shots: list[tuple[float, str]], moved: dict[float, str] | None = None) -> dict | None:
    """{"n", "moving_pct", "counter_pct", "fault", "fault_n"} over his last RECENT_N first shots
    ((unix time, class), in time order; `moved`: coach.dmfault.find); fewer so far: None."""
    if not (fault := dmfault.find(shots, moved)):
        return None
    last = [c for _, c in shots[-RECENT_N:]]
    pct = {c: round(100 * last.count(c) / len(last), 1) for c in ("moving", "counter")}
    return {"n": len(last), "moving_pct": pct["moving"], "counter_pct": pct["counter"], **fault}


def hint(a: dict, ev: dict, now: float | None = None) -> str | None:
    """What he has to do now (the lock's strip and the app show it), None: nothing. DM starts
    CS2 in the menu and he queues himself; with nothing saying so he took the menu for a map
    that failed to load (kuhy, 2026-12-17: "clicked start but it failed to load the map")."""
    if a.get("drill") == "match":  # ▶ match: queue Premier (coach.matchqueue)
        return matchqueue.hint(a, ev, now)
    if a.get("map") == rmspawn.MAP:  # Recoil Master: onto the range (coach.rmspawn)
        return rmspawn.follow(a, ev, now)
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
    say = (dmoffgun.warn(rules, now), step, warning(rules | {"recent": dmwarn.held(a["started"], rules.get("recent"), now)}, not step),
           dmvideo.look(a["started"], now), demo)  # his video growing, checked from the start (coach.dmvideo)
    return " · ".join(w for w in say if w) or None


def warning(rules: dict, run: bool = True) -> str | None:
    """In DM: the rule he is breaking right now (pick 1797510961-4: 80 % of kills must be with
    his guns and he only found out afterwards). Off-list gun kills, sprays past the burst, then
    (under "tap") the session's moving share (`run`: no map target line says it) and the
    dominant fault of his last first shots (coach.dmfault)."""
    say = []
    if lost := {g: k for g, k in (rules.get("lost") or {}).items() if g not in RULE_LOST}:
        guns = ", ".join(g.removeprefix("weapon_") for g in lost)
        this = f"; this session: {g.removeprefix('weapon_')}" if (g := rules.get("gun")) else ""  # coach.dmgun
        say.append(f"Not your gun ({guns}{this}): {sum(lost.values())} kills not counted")
    if any(c.get("ok") is False and c.get("what", "").startswith("bursts") for c in rules.get("checks") or []):
        say.append("Spray past 5 bullets: tap or burst")
    say += [w for w in (dmrun.running(rules) if run else None,  # the session's moving share from his 10th first shot
                        dmfault.cue(rules.get("recent"))) if w]
    return " · ".join(say) or None
