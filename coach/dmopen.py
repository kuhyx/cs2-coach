"""Rule deathmatch: the first shot that opened the fight each kill came from (coach.dmdrill
re-exports gun_kills).

Each rise of the GSI kill counter is a kill at that post's time (GSI posts within half a
second of it). Its opening is the last first shot (coach.inputs: still, counter, release or
moving) before it, if that shot was at most OPENING_S before the kill or mouse1 was still in
use then (a fight of taps or a burst opened by it: his click chains run 0.76 s at the median
and 21 % of them past 1.5 s, DM 12-18).

The window runs to the kill's post, so a late post took a good kill away (review 1798639876: 12 of
43 kills lost as "no shot within 1.5 s", against 3 and 6 the two sessions before). So with neither,
look back LOOKBACK_S for his last chain of clicks (the first shot and the follow-ups coach.dmlast
gives it) and take that first shot, unless another kill or death lies between that shot and the
post: that chain's fight ended there. A kill still without a shot is UNMATCHED ("none"): the coach
does not know how he opened it, so it is not LOST. It still does not count (the score and its gate
stay as measured); the review shows the score's upper end next to it (keep(), line()).

Under "tap" a kill counts only opened STOPPED, still or counter-strafed (review 1797520982:
release stops passed and the score read 36.6 while he shot more and more on the move); the
rest is lost by its opening (LOST, rules["lost"]) or not matched (rules["unmatched"]). With no first shot logged in the whole
session (no input log) nothing is judged: every kill counts ("?").

A kill's gun is the one in his hands in its post, or, in a post with none (his death or a
switch: review 1797522104, 2 of 31 kills went to "?"), the last gun his own posts showed in the
GUN_RECALL_S before it; "?" only with none in that time. A post naming the medi-shot counts as one
with none: it kills nothing, and he draws it right after a kill, before that kill's late post
(idea 1798638284-2: an AK kill at video 626.5 went to the medi-shot and was lost).
"""
from __future__ import annotations

import bisect

from coach import dmcounter
from coach.dmlast import Live
from coach.session_math import death_times, kill_times, on_live

OPENING_S = 1.5               # s from the opening first shot (or his last click) to the kill
LOOKBACK_S = 2.5              # ...or from the end of his last chain, with no kill or death since
CHAIN_GAP_S = Live.GAP / 1000  # a press this soon after the one before is the same chain
UNMATCHED = "none"            # an opening(): no shot of his found for the kill
STOPPED = ("still", "counter")  # under "tap": the kill counts
MOVING = "moving first shot"  # rules["lost"]: tap kills opened on the move
LOST = {"moving": MOVING, "release": "let go, no counter-tap"}
GUN_RECALL_S = 2.0            # s back a post with no gun looks for the last one in his hands
# rules["lost"] keys that are no gun; the second and third are old sessions' names
RULE_LOST = ("not headshots", "released stop (slid)", "no shot within 1.5 s", *LOST.values())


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
            held: list[tuple[float, float | None]], downs: list[float], cuts: list[float] | tuple = ()) -> str:
    """The class of the first shot that opened the fight of a kill at `t`, "none" if none
    did, "?" with no first shot logged (`ts`: the shots' times; `downs`: the holds' starts;
    `cuts`: his other kills' and his deaths' times, for the longer look-back)."""
    if not shots:
        return "?"
    i = bisect.bisect_right(ts, t)
    if not i:
        return UNMATCHED
    j = bisect.bisect_right(downs, t)
    firing = bool(j) and (held[j - 1][1] is None or held[j - 1][1] >= t - OPENING_S)
    if t - ts[i - 1] <= OPENING_S or firing or _chain(t, ts[i - 1], held[:j], cuts):
        return shots[i - 1][1]
    return UNMATCHED


def _chain(t: float, first: float, held: list[tuple[float, float | None]], cuts: list[float] | tuple) -> bool:
    """The chain the first shot at `first` began is his last clicking before `t`, ended at most
    LOOKBACK_S before it, with no other kill or death (`cuts`) since that shot."""
    chain = [h for h in held if h[0] >= first - 0.001]  # its own press, to the logs' ms
    if not chain or any(b[0] - a[0] > CHAIN_GAP_S for a, b in zip(chain, chain[1:])):
        return False  # a later click that was no first shot (dead, a knife): not the chain
    end = chain[-1][1]
    return end is not None and end >= t - LOOKBACK_S and not any(first < c < t for c in cuts)


def gun_kills(a: dict, samples: list[dict], shots: list[tuple[float, str]] | None = None,
              clicks: list[tuple[float, str, str]] | None = None, each: list | None = None) -> dict[str, list]:
    """{gun: [kills, headshot kills, {opening: kills}]} in DM: each rise of the GSI counters
    goes to the gun in his hands in that post (none or the medi-shot: the last one within GUN_RECALL_S),
    and to the opening of its fight (opening();
    `shots`: (unix time, class) in time order; `clicks`: (unix time, kind, code);
    `each` collects each rise: (post time, gun, kills, headshot kills, opening), coach.dmholds)."""
    out: dict[str, list] = {}
    prev: tuple[int, int] | None = None
    shots = shots or []
    ts = [t for t, _ in shots]
    held = spans(clicks or [])
    downs = [d for d, _ in held]
    last: tuple[float, str] | None = None  # (time, gun) of his last post with a gun
    cuts = sorted(kill_times(a, samples) + death_times(a, samples))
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
            how = opening(s["t"], shots, ts, held, downs, [c for c in cuts if c < round(s["t"], 2)])
            c[2][how] = c[2].get(how, 0) + k - prev[0]
            if each is not None:
                each.append((s["t"], str(gun or "?"), k - prev[0], max(0, h - prev[1]), how))
        prev = (k, h)
    return out


def counted(own: list[list]) -> int:
    """His-gun kills that count under "tap": opened STOPPED, or not judged."""
    return sum(n for _, _, by in own for how, n in by.items() if how not in LOST and how != UNMATCHED)


def lost(own: list[list]) -> dict[str, int]:
    """His-gun kills "tap" took away, by opening (LOST's names), the moving ones first."""
    out = {name: sum(by.get(how, 0) for _, _, by in own) for how, name in LOST.items()}
    return {name: n for name, n in out.items() if n}


def keep(own: list[list], n_counted: int, per10: float | None, score: float | None, checks: list[dict]) -> dict:
    """rules["unmatched"]: his-gun kills with no shot found, and with a score also [score, upper]:
    what it would be had they all counted, held by the same gate (coach.dmcounter); {} with none."""
    if not (n := sum(by.get(UNMATCHED, 0) for _, _, by in own)):
        return {}
    if score is None or not per10:
        return {"unmatched": n}
    return {"unmatched": n, "score_range": [score, dmcounter.gate(round((n_counted + n) * per10, 1), checks)]}


def line(rules: dict) -> str:
    """The review line's "; score 8.1, up to 17.8 with 12 not matched", "" with all matched."""
    if not (n := rules.get("unmatched")):
        return ""
    if not (r := rules.get("score_range")):
        return f"; {n} not matched"
    return f"; score {r[0]}, up to {r[1]} with {n} not matched"
