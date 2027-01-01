"""Rule deathmatch, live: the strip names his dominant fault, not just his moving share (review
1797584299: his problem had moved from running to released stops, 31 % of his first shots and
their largest class, and "STOP before click: last 15 moving N %" never said that the fix is to tap
the other key instead of just letting go).

Over his last N (20) first shots under "tap" it counts the three bad classes, each with its fix:

  release   a key let go without the other one tapped (coach.inputs "release"):
            "Counter 9/20: A↔D"
  ad        moving on A/D (held, or let go under FAST_RELEASE_MS): "Strafing 6/20"
  ws        moving on W/S alone: "Walking 4/20: S"

A moving first shot is one of two habits (idea 1798640852-4: of 7 stills, 3 had A or D down, 4 were
clicked 22-84 ms after the keys came up): "held", a run key still down, or "early", a counter (its key
may still be down: coach.countertap) or release stop (coach.dmlast.Live.by_keys, so it has a stop ms)
clicked before his speed was down. The fault is
chosen on both together, as before, so splitting cannot hand the cue to another fault; when most of the
named one's are early, the cue counts those instead ("Tap" or "Wait", below). That wording has LEAD
too: it changes once early or held leads the other by LEAD, or fewer than LEAD are early (on his sessions
99 changes over 2743 shown steps, 205 without it, 68 of them the fault's own). Both counts go to the
review (line()).

The early ones are two habits with two fixes (idea 1798641538-1: in 9 of 12 stills of one session the
keys were up 37-110 ms before the click): after a tap (counter) the fix is to wait a moment longer, after
letting go (release) it is to tap the other key. split() counts them apart with each one's median ms from
stop to click, for the review line, and names each by its time for its still (coach.reviewframes). "early_step" counts
those out of a step from standing (idea 1798833806-0, coach.dmlast.Live.steps), review line and console
only. Beside the
ms, the median u/s at the click and the gun's limit (idea 1798833806-1: 59 ms after letting go says nothing of
whether he was at 80 or 200 u/s).

The cue says the fix most of the named fault's early ones need (idea 1798460611-1: "Early 5/20" read the
same for both): after letting go "Tap A↔D 5/20", or "Tap S 5/20" when he walks; after a tap "Wait 5/20". The
number is all of the early ones. A tie keeps the word it has, at first letting go. No LEAD here: with
it 35 of the 284 early cues he would have seen, a look every 30 s, told him the fix of the fewer; without
it none do, for 104 changes of wording instead of 90 over his sessions, and dmwarn sounds on neither.

The largest one is named, ties to the first above. It changes only once another one leads it by
LEAD (3) first shots, so the cue doesn't flicker: find() walks his whole session window by window,
so each poll (a process of its own) gets the same answer with no state. While the named one is
too few to show, the largest takes over at once. It shows while it is over WARN_PCT (15 %) of
the window: more than 3 of 20. coach.dmwarn.held looks every 30 s, with a sound as a cue comes
on or changes; coach.dmhint puts it where "STOP before click: last 15 moving N %" was.
"""
from __future__ import annotations

from statistics import median, mode

from coach.dmlast import HOW
from coach.report import TARGETS

N = 20                        # his last first shots it looks at
LEAD = 3                      # first shots another fault (or early against held) must lead by to replace it
FAULTS = ("release", "ad", "ws")  # ties go to the first
WARN_PCT = TARGETS["moving_first_shots_pct"][0]  # % of the window: the cue shows over this (dmwarn's)
CUES = {"release": "Counter {n}/{of}: A↔D",  # let-go stops: the fix is to tap the other key
        "ad": "Strafing {n}/{of}",
        "ws": "Walking {n}/{of}: S"}  # S stops him
TAP = {"ad": "Tap A↔D {n}/{of}", "ws": "Tap S {n}/{of}"}  # early clicks, most after letting go: by the named fault
WAIT = "Wait {n}/{of}"  # most after a tap


def _over(n: int) -> bool:
    return 100 * n / N > WARN_PCT


def find(shots: list[tuple[float, str]], moved: dict[float, str] | None = None,
         soon: dict[float, str] | None = None) -> dict | None:
    """{"fault", "fault_n"}: the named fault over his last N first shots ((unix time, class) in time
    order; `moved`: a moving one's key, "ad" or "ws", by its time, A/D if unknown), None: under N.
    `soon`: each early click's HOW words by its time (split()'s "early_t"); "early": the named moving fault's
    early clicks and "early_how" what most of them came after ("release" or "counter"), only when they are cued."""
    seq = [(moved or {}).get(u, "ad") if c == "moving" else c for u, c in shots]
    how = [(soon or {}).get(u, "") if c == "moving" else "" for u, c in shots]
    cur, n, early, said, tapped = "", {}, 0, False, False
    for i in range(N, len(seq) + 1):
        win = seq[i - N:i]
        n = {f: win.count(f) for f in FAULTS}
        top = max(FAULTS, key=n.__getitem__)
        if anew := not cur or not _over(n[cur]) or n[top] >= n[cur] + LEAD:
            cur = top
        why = [h for f, h in zip(win, how[i - N:i]) if f == cur and h]
        early = len(why)
        lead = 2 * early - n[cur]
        if anew or abs(lead) >= LEAD:
            said = lead > 0
        said = said and early >= LEAD
        taps = 2 * why.count(HOW["counter"]) - early
        tapped = said and (taps > 0 or tapped and not taps)  # a tie keeps the word it has
    if not cur:
        return None
    return {"fault": cur, "fault_n": n[cur]} | ({"early": early, "early_how": "counter" if tapped else "release"} if said else {})


def shown(recent: dict | None) -> bool:
    """The window's fault is over WARN_PCT: the strip names it."""
    return bool(recent and recent.get("fault") in CUES and _over(recent.get("fault_n") or 0))


def cue(recent: dict | None) -> str | None:
    """The strip's line for it, None: nothing over WARN_PCT."""
    if not recent or not shown(recent):
        return None
    if how := recent.get("early_how"):  # none in a look saved before it: the fault's own words
        return (WAIT if how == "counter" else TAP[recent["fault"]]).format(n=recent["early"], of=N)
    return CUES[recent["fault"]].format(n=recent["fault_n"], of=N)


def split(how: dict[float, str], stop_at: dict[float, int], speeds: dict[float, tuple[int, int]],
          steps: dict[float, int]) -> dict:
    """The early clicks (`how`: "counter" or "release" by shot time) apart: each kind's count and median
    stop to click ms and u/s at the click (`speeds`: each shot's (u/s, limit); None with none), "early_limit"
    the limit most of them had (a side's gun), "early_step" and its median from `steps` (press to click ms
    by time), and, with any, "early_t" [(time, words)] for the review's stills."""
    out: dict = {"early_step": len(steps), "early_step_ms": round(median(steps.values())) if steps else None}
    for k in HOW:
        ms = [stop_at[u] for u, c in how.items() if c == k]
        at = [speeds[u][0] for u, c in how.items() if c == k]
        out |= {f"early_{k}": len(ms), f"early_{k}_ms": round(median(ms)) if ms else None,
                f"early_{k}_speed": round(median(at)) if at else None}
    out["early_limit"] = mode(speeds[u][1] for u in how) if how else None
    return out | ({"early_t": [(u, HOW[c]) for u, c in how.items()]} if how else {})


def keep(first: dict) -> dict:
    """The moving first shots' keys for coach.dmdrill's rules: by key, held against early, and early by stop."""
    keys = ("moving_ws_pct", "moving_ad_pct", "moving_held", "moving_early",
            "early_limit",
            *(f"early_{k}{s}" for k in HOW for s in ("", "_ms", "_speed")), "early_step", "early_step_ms")
    return {k: first.get(k) for k in keys}


def _early(rules: dict) -> str:
    """"3 early (...)" on a session judged before the split, else each kind's count and median."""
    got = [(rules.get(f"early_{k}") or 0, words, rules.get(f"early_{k}_ms")) for k, words in HOW.items()]
    if not any(n for n, _, _ in got):
        return f"{rules.get('moving_early') or 0} early (stopping, still too fast)"
    out = "early (stopping, still too fast): " + "; ".join(
        f"{n} {words}" + (f", median {ms} ms" if n else "") for n, words, ms in got)
    if n := rules.get("early_step"):
        out += f"; of these, {n} a step from standing, median {rules.get('early_step_ms')} ms after the press"
    return out


def line(rules: dict) -> str:
    """The review's part: his moving first shots held against early, the early ones by stop; "" with neither."""
    held, early = rules.get("moving_held") or 0, rules.get("moving_early") or 0
    return f"; first shots on the move: {held} with a key held, {_early(rules)}" if held or early else ""
