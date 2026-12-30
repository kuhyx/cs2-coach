"""Rule deathmatch, live: the strip names his dominant fault, not just his moving share (review
1797584299: his problem had moved from running to released stops, 31 % of his first shots and
their largest class, and "STOP before click: last 15 moving N %" never said that the fix is to tap
the other key instead of just letting go).

Over his last N (20) first shots under "tap" it counts the three bad classes, each with its fix:

  release   a key let go without the other one tapped (coach.inputs "release"):
            "Let-go stops 9/20: TAP the other key, then click"
  ad        moving on A/D (held, or let go under FAST_RELEASE_MS): "Shooting mid-strafe 6/20"
  ws        moving on W/S alone: "Shooting while walking forward 4/20: S to stop"

A moving first shot is one of two habits (idea 1798640852-4: of 7 stills, 3 had A or D down, 4 were
clicked 22-84 ms after the keys came up): "held", a key still down, or "early", a counter or release
stop (coach.dmlast.Live.by_keys, so it has a stop ms) clicked before his speed was down. The fault is
chosen on both together, as before, so splitting cannot hand the cue to another fault; when most of the
named one's are early, the cue is "Early clicks 4/20: wait for the stop" instead. That wording has LEAD
too: it changes once early or held leads the other by LEAD, or fewer than LEAD are early (on his sessions
99 changes over 2743 shown steps, 205 without it, 68 of them the fault's own). Both counts go to the
review (line()).

The early ones are two habits with two fixes (idea 1798641538-1: in 9 of 12 stills of one session the
keys were up 37-110 ms before the click): after a tap (counter) the fix is to wait a moment longer, after
letting go (release) it is to tap the other key. split() counts them apart with each one's median ms from
stop to click, for the review line, and names each by its time for its still (coach.reviewframes).

The largest one is named, ties to the first above. It changes only once another one leads it by
LEAD (3) first shots, so the cue doesn't flicker: find() walks his whole session window by window,
so each poll (a process of its own) gets the same answer with no state. While the named one is
too few to show, the largest takes over at once. It shows while it is over WARN_PCT (15 %) of
the window: more than 3 of 20. coach.dmwarn.held looks every 30 s, with a sound as a cue comes
on or changes; coach.dmhint puts it where "STOP before click: last 15 moving N %" was.
"""
from __future__ import annotations

from statistics import median

from coach.dmlast import HOW
from coach.report import TARGETS

N = 20                        # his last first shots it looks at
LEAD = 3                      # first shots another fault (or early against held) must lead by to replace it
FAULTS = ("release", "ad", "ws")  # ties go to the first
WARN_PCT = TARGETS["moving_first_shots_pct"][0]  # % of the window: the cue shows over this (dmwarn's)
CUES = {"release": "Let-go stops {n}/{of}: TAP the other key, then click",
        "ad": "Shooting mid-strafe {n}/{of}",
        "ws": "Shooting while walking forward {n}/{of}: S to stop",
        "early": "Early clicks {n}/{of}: wait for the stop"}


def _over(n: int) -> bool:
    return 100 * n / N > WARN_PCT


def find(shots: list[tuple[float, str]], moved: dict[float, str] | None = None,
         stopped: dict[float, int] | None = None) -> dict | None:
    """{"fault", "fault_n"}: the named fault over his last N first shots ((unix time, class) in time
    order; `moved`: a moving one's key, "ad" or "ws", by its time, A/D if unknown), None: under N.
    `stopped`: the stop ms by time; "early": the named moving fault's early clicks, only when they are cued."""
    seq = [(moved or {}).get(u, "ad") if c == "moving" else c for u, c in shots]
    soon = [c == "moving" and u in (stopped or {}) for u, c in shots]
    cur, n, early, said = "", {}, 0, False
    for i in range(N, len(seq) + 1):
        win = seq[i - N:i]
        n = {f: win.count(f) for f in FAULTS}
        top = max(FAULTS, key=n.__getitem__)
        if anew := not cur or not _over(n[cur]) or n[top] >= n[cur] + LEAD:
            cur = top
        early = sum(f == cur and e for f, e in zip(win, soon[i - N:i]))
        lead = 2 * early - n[cur]
        if anew or abs(lead) >= LEAD:
            said = lead > 0
        said = said and early >= LEAD
    if not cur:
        return None
    return {"fault": cur, "fault_n": n[cur]} | ({"early": early} if said else {})


def shown(recent: dict | None) -> bool:
    """The window's fault is over WARN_PCT: the strip names it."""
    return bool(recent and recent.get("fault") in CUES and _over(recent.get("fault_n") or 0))


def cue(recent: dict | None) -> str | None:
    """The strip's line for it, None: nothing over WARN_PCT."""
    if not recent or not shown(recent):
        return None
    if early := recent.get("early"):
        return CUES["early"].format(n=early, of=N)
    return CUES[recent["fault"]].format(n=recent["fault_n"], of=N)


def split(how: dict[float, str], stop_at: dict[float, int]) -> dict:
    """The early clicks (`how`: "counter" or "release" by shot time) apart: each kind's count and median
    stop to click ms (None with none), and, with any, "early_t" [(time, words)] for the review's stills."""
    out: dict = {}
    for k in HOW:
        ms = [stop_at[u] for u, c in how.items() if c == k]
        out |= {f"early_{k}": len(ms), f"early_{k}_ms": round(median(ms)) if ms else None}
    return out | ({"early_t": [(u, HOW[c]) for u, c in how.items()]} if how else {})


def keep(first: dict) -> dict:
    """The moving first shots' keys for coach.dmdrill's rules: by key, held against early, and early by stop."""
    keys = ("moving_ws_pct", "moving_ad_pct", "moving_held", "moving_early",
            *(f"early_{k}{s}" for k in HOW for s in ("", "_ms")))
    return {k: first.get(k) for k in keys}


def _early(rules: dict) -> str:
    """"3 early (...)" on a session judged before the split, else each kind's count and median."""
    got = [(rules.get(f"early_{k}") or 0, words, rules.get(f"early_{k}_ms")) for k, words in HOW.items()]
    if not any(n for n, _, _ in got):
        return f"{rules.get('moving_early') or 0} early (keys up, still too fast)"
    return "early (keys up, still too fast): " + "; ".join(
        f"{n} {words}" + (f", median {ms} ms" if n else "") for n, words, ms in got)


def line(rules: dict) -> str:
    """The review's part: his moving first shots held against early, the early ones by stop; "" with neither."""
    held, early = rules.get("moving_held") or 0, rules.get("moving_early") or 0
    return f"; first shots on the move: {held} with a key held, {_early(rules)}" if held or early else ""
