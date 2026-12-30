"""Rule deathmatch, live: what he has to do now, for the lock's strip (cs2-guard's _strip shows
the live "hint"). In the menu: queue. On the map: the rule he is breaking right now.

Under "tap" that includes his last RECENT_N (20) first shots (review 1797514568: 26.2 % of his
first shots were on the move and he only learned it after 11.6 minutes, too late to correct).
coach.dmdrill.judge puts their shares and dominant fault in rules["recent"] (recent()); hint()
takes them through coach.dmwarn.held (a look every 30 s, a sound as it comes on, review 1797520982),
warning() names the fault with its fix, "Counter 9/20: A↔D"
(coach.dmfault, review 1797584299: it said "STOP before click: last 15 moving N %").
Before it, from his 10th first shot, the session's running moving share, and a bell on each
moving first shot (coach.dmrun, review 1797522104); on the map the map's target line has its
own "now" instead (fewer lines on the strip). First of all "Not your gun: buy AK/M4A1-S"
while an off-list primary is in his hands, from spawn, before any kill is lost (coach.dmoffgun). After them "Video not recording" when the session's video stopped growing (coach.dmvideo). No demo
of a DM map: `record` is a cheat command since CS2's 2025-12-09 build, refused on Valve's servers.
On the map under "tap", from his first spawn, the map's own moving target, "Map 2 target: ≤ 25 % moving · now 31 %" (coach.dmstep).
Between maps of a block short of its minutes: queued again, "Queue now" (coach.dmblock).
ONE message at a time (review 1797840367: up to five joined with " · ", against kuhy's one-sentence
rule): the wrong gun in his hands, then video not recording, then the
dominant fault, then the map target, then the session's tallies (kills with other guns, sprays
past 5 bullets, the running moving share). Between maps the block's line and his kill rate per
opening (coach.dmrate) and by hold length (coach.dmholds), follow-up taps on the move
(coach.dmfollow), the moving share with the clicks just before a death (coach.dmlate), and on
the map each message ranked under the one shown, go to his console (coach.dmconsole) and the review (the session's evidence).
"""
from __future__ import annotations

import time

from coach import (
    dmblock,
    dmconsole,
    dmfault,
    dmfollow,
    dmholds,
    dmlate,
    dmoffgun,
    dmqueue,
    dmrate,
    dmrequeue,
    dmrun,
    dmstep,
    dmvideo,
    dmwarn,
    matchqueue,
    rmspawn,
)
from coach.dmopen import RULE_LOST  # rules["lost"] keys that are no gun
from coach.dmwarn import RECENT_N  # his last first shots the warning looks at

QUEUE = "Queue: Deathmatch"
QUEUEING = "Queueing…"
SEARCHING = "Searching…"
LOADING = "Loading…"
NO_QUEUE_S = 180  # still in the menu: offer a drill that opens on a map
NO_QUEUE = "Queue ▶ / ■ Strafe"


def recent(shots: list[tuple[float, str]], moved: dict[float, str] | None = None,
           soon: dict[float, str] | None = None) -> dict | None:
    """{"n", "moving_pct", "counter_pct", "fault", "fault_n"} over his last RECENT_N first shots
    ((unix time, class), in time order; `moved`, `soon`: coach.dmfault.find); fewer so far: None."""
    if not (fault := dmfault.find(shots, moved, soon)):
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
        if ev.get("on_map") and a.get("stage") != "score":
            dmvideo.look(a["started"], now or time.time(), a["drill"])  # its video grows, else the recorder restarts
        return rmspawn.follow(a, ev, now)
    if a.get("drill") != "dm":
        return None
    now = now or time.time()
    if not ev.get("seen_map"):
        if dmrequeue.dead(a["started"]):
            return QUEUE  # died with the desktop: his click until it runs again
        if now - dmrequeue.since(a["started"]) >= NO_QUEUE_S:
            return NO_QUEUE
        return {"trying": QUEUEING, "queued": SEARCHING}.get(dmqueue.state(a["started"]) or "", QUEUE)
    rules = ev.get("rules") or {}
    if a.get("stage") == "score":  # over: no more looks, nor sounds
        return warning(rules | {"recent": None})
    if gap := dmblock.watch(a, ev, now):  # back in the menu, short of his minutes: queued again
        waited, st, say = gap
        q = {"loading": LOADING, "trying": QUEUEING, "queued": SEARCHING}.get(st or "", QUEUE)
        rate = (f" · {r}" if (r := dmrate.live(rules)) else "") + dmfollow.live(rules) + dmlate.live(rules) + dmholds.live(rules)
        dmconsole.once(a, f"Between maps: {say}{rate}")  # the strip: the queue alone
        return QUEUE if waited >= dmblock.NUDGE_S[0] and st != "queued" else q
    dmrun.bell(a["started"], rules.get("moving_n"))  # a bell on each moving first shot (coach.dmrun)
    step = dmstep.live(rules) if ev.get("on_map") else None  # the map's moving target (coach.dmstep)
    held = dmwarn.held(a["started"], rules.get("recent"), now)  # every look and sound runs, one message shows
    video = dmvideo.look(a["started"], now)  # his video growing, checked from the start (coach.dmvideo)
    tally = _tallies(rules, not step)
    ranked = (dmoffgun.warn(rules, now), video, dmfault.cue(held), step, *tally)
    shown = _first(*ranked)
    for t in ranked:  # each message ranked under the one shown: his console
        if t != shown:
            dmconsole.once(a, t)
    return shown


def _first(*say: str | None) -> str | None:
    return next((w for w in say if w), None)


def warning(rules: dict, run: bool = True) -> str | None:
    """In DM: the rule he is breaking right now (pick 1797510961-4: 80 % of kills must be with
    his guns and he only found out afterwards), one message: (under "tap") the dominant fault of
    his last first shots (coach.dmfault), else the first of _tallies()."""
    return _first(dmfault.cue(rules.get("recent")), *_tallies(rules, run))


def _tallies(rules: dict, run: bool) -> list[str]:
    """The session's tallies, in order: off-list gun kills, sprays past the burst, (under "tap")
    the session's moving share (`run`: no map target line says it)."""
    say = []
    if lost := {g: k for g, k in (rules.get("lost") or {}).items() if g not in RULE_LOST}:
        guns = ", ".join(g.removeprefix("weapon_") for g in lost)
        this = f" → {g.removeprefix('weapon_')}" if (g := rules.get("gun")) else ""  # coach.dmside: the gun that counts
        say.append(f"{guns}: {sum(lost.values())} ✗{this}")  # kills that do not count
    if any(c.get("ok") is False and c.get("what", "").startswith("bursts") for c in rules.get("checks") or []):
        say.append("Burst ≤5")
    return say + [w for w in (dmrun.running(rules) if run else None,) if w]  # from his 10th first shot
