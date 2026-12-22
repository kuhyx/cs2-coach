"""His aim bias over his last blind misses in the lineups drill (review 1797596074: all 3 blind
misses that day were low, 3.7°, 44.3° and 27.0°, and left, 6.3°, 9.8° and 2.1°, and the why's
"44.3° up" read like where he aimed).

The plugin (NadeDrill Bias.cs) logs on every missed row "dpitch" and "dyaw": his angles at the
release less the lineup's, in the game's angles (pitch + is down, yaw + is left), so dpitch > 0
he aimed LOW (the fix: aim higher), dyaw > 0 he aimed LEFT (aim more right); null on a stuck
row (a landed one logs it too since review 1797683317, coach.nadeaim; it is no miss here). Its why says the fix, "aim 44° HIGHER, 10° more RIGHT". It keeps his blind throws
(view blind, not shown, not target_suspect, not a sibling's lineup; landed, or a miss with its
error). Only his last LAST misses under SMALL degrees off (hypot(dpitch, dyaw)) count as bias
(review 1797683317: "3/4 HIGH (avg 5°)" on a first throw that then went 12° LOW; that day's first
throws missed 15 high, 15 high, 10 low and 12 low on 4 lineups: pictures he did not know, no
height habit). Once MIN or more of them from LINEUPS or more lineups and SHARE share a direction,
a blind throw's HUD says so in place of the technique line, "A Car Bottom Flash: 3 misses LOW
(avg 4°): check the height anchor", until it expires (coach.nadestale). A blind first throw whose last blind throw of that lineup missed by
SMALL or more shows FRESH there instead (one landed since: no new picture). The row's "bias" is
the line its throw showed. score() is the same over a session's rows (coach.nadedrill.score's
"aim_bias").

STAGED are the self-test's earlier blind misses (coach.nadetest's taught.jsonl, which the plugin's
test session reads as its past rows): 3 small low ones on 3 lineups, so a blind throw shows
"3/3 LOW", and a big one on the self-test's first lineup, whose first throw shows FRESH.
"""
from __future__ import annotations

import math

from coach import nadestale

LAST, MIN, LINEUPS, SHARE, DEG, SMALL = 10, 3, 2, 0.75, 0.5, 6.0   # the plugin's Bias.Last, Min, Lineups, Share, Deg, Small
FRESH = "NEW PICTURE: name your height and side anchors first"   # the plugin's Bias.Fresh
AXES = (("dpitch", "LOW", "HIGH", "height"), ("dyaw", "LEFT", "RIGHT", "side"))
STAGED_DPITCH = (3.7, 4.4, 2.7)   # small and low, on 3 lineups
STAGED_BIG = (12.0, -13.0)        # review 1797683317's spot 4: 12° low... the lineup's first throw is FRESH
STAGED_NADE = "smokegrenade"   # the staged misses' grenade (coach.nadebiasclass)
TEST_OFF = 20.0   # the plugin's TestOffDeg: the bot's off throws go this far left (dyaw +)


def _err(r: dict) -> bool:
    return all(isinstance(r.get(k), (int, float)) for k in ("dpitch", "dyaw"))


def small(r: dict) -> bool:
    """A miss under SMALL degrees off (a landed throw is none)."""
    return r.get("landed") is False and _err(r) and math.hypot(r["dpitch"], r["dyaw"]) < SMALL


def blind(rows: list[dict]) -> list[dict]:
    """His blind throws (landed, or missed with their error), oldest first."""
    return [r for r in rows if isinstance(r, dict) and r.get("view") == "blind" and not r.get("shown")
            and not r.get("suspect") and not r.get("wrong_lineup") and not r.get("rush")
            and (r.get("landed") is True or r.get("landed") is False and _err(r))]


def misses(rows: list[dict]) -> list[dict]:
    """His last LAST blind misses under SMALL, oldest first."""
    return [r for r in blind(rows) if small(r)][-LAST:]


def key(r: dict) -> tuple:
    return r.get("map"), r.get("label")


def line(rows: list[dict], now: float | None = None) -> str | None:
    """The plugin's Bias.Line: the HUD's line over `rows`' misses() at unix time `now`, None without a
    shared direction or once expired (coach.nadestale: the lineup named, old lines dropped)."""
    bl, ms = blind(rows), misses(rows)
    n, best, top = len(ms), None, -1.0
    last = max((i for i, r in enumerate(bl) if small(r)), default=0)
    if n < MIN or len({key(r) for r in ms}) < LINEUPS or nadestale.expired(bl[last + 1:], bl[last], now):
        return None
    for k, plus, minus, anchor in AXES:
        mean = sum(r[k] for r in ms) / n
        p, q = sum(r[k] > DEG for r in ms), sum(r[k] < -DEG for r in ms)
        if max(p, q) < SHARE * n or abs(mean) <= top:
            continue
        way = [r for r in ms if (r[k] if p >= q else -r[k]) > DEG]
        best, top = f"{nadestale.named(way)} {plus if p >= q else minus} (avg {abs(mean):.0f}°): check the {anchor} anchor", abs(mean)
    return best


def new(rows: list[dict], lineup: tuple) -> bool:
    """The plugin's Bias.New: his last blind throw of `lineup` (key()) missed by SMALL or more."""
    last = [r for r in blind(rows) if key(r) == lineup][-1:]
    return bool(last) and last[0]["landed"] is False and not small(last[0])


def score(rows: list[dict]) -> dict:
    """"aim_bias" over the session's last blind misses under SMALL: their signed means, how many went
    each way and the HUD's line; "big": the blind misses SMALL or more off (no bias: pictures he did
    not know); None without a blind miss."""
    ms = misses(rows)
    big = sum(r["landed"] is False and not small(r) for r in blind(rows))
    if not ms:
        return {"aim_bias": None if not big else {"n": 0, "big": big, "line": None}}
    mean = {k: round(sum(r[k] for r in ms) / len(ms), 1) for k, *_ in AXES}
    ways = {w: sum(s * r[k] > DEG for r in ms) for k, plus, minus, _ in AXES for w, s in ((plus.lower(), 1), (minus.lower(), -1))}
    from coach import nadebiasclass   # it imports this module
    last = blind(rows)[-1].get("nade")   # the line his next throw of that grenade shows (coach.nadebiasclass)
    return {"aim_bias": {"n": len(ms), "big": big, **mean, **ways, "line": nadebiasclass.line(rows, nadestale.now(rows), last),
                         "sign": "dpitch > 0 aimed low (aim higher), dyaw > 0 aimed left (aim more right)"}}


def staged(mp: str, label: str) -> list[dict]:
    """The self-test's earlier blind misses (see the module): the small ones on another map, the big
    one on `label` of `mp`; all smokes (STAGED_NADE: another grenade's throws show them "From your SMOKES:")."""
    old = {"session": "e2e-earlier", "view": "blind", "landed": False, "nade": STAGED_NADE}
    return [old | {"map": "de_other", "label": f"bias {i}", "dpitch": d, "dyaw": 0.0} for i, d in enumerate(STAGED_DPITCH)] \
        + [old | {"map": mp, "label": label, "dpitch": STAGED_BIG[0], "dyaw": STAGED_BIG[1]}]


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows (with "landed")."""
    from coach import nadebiasclass   # it imports this module
    thrown = [r for r in rows if r.get("how") != "stuck"]
    missed = [r for r in thrown if not r["landed"]]
    err = [r for r in missed if _err(r)]
    first = line(staged("de_x", "x")[:-1])
    prior, off = staged("de_x", "x")[:-1], []   # the line each blind throw should show (coach.nadestale, nadebiasclass)
    for r in rows:
        if r.get("view") == "blind" and not r.get("shown") and r.get("bias") not in (FRESH, nadebiasclass.line(prior, r.get("t"), r.get("nade"))):
            off.append(r)
        prior.append(r)
    return [("every missed throw logged its signed error (dpitch, dyaw), a stuck one none",
             bool(missed) and err == missed
             and all(r.get("dpitch") is None and r.get("dyaw") is None for r in rows if r.get("how") == "stuck")),
            (f"a throw {TEST_OFF:.0f}° off to the left: dyaw {TEST_OFF:.0f}, its why the fix \"{TEST_OFF:.0f}° more RIGHT\"",
             any(abs(r["dyaw"] - TEST_OFF) <= 0.1 and abs(r["dpitch"]) <= 0.1 and f"aim {TEST_OFF:.0f}° more RIGHT" in str(r.get("why"))
                 for r in err)),
            (f"the earlier small blind misses' bias on a blind throw's HUD: \"{first}\", none off a blind throw",
             any(r.get("bias") in (first, f"{nadebiasclass.PREFIX}SMOKES: {first}") for r in rows if r.get("view") == "blind")
             and all(r.get("bias") is None for r in rows if r.get("view") != "blind" or r.get("shown"))),
            (f"a lineup missed {math.hypot(*STAGED_BIG):.0f}° off before: its blind first throw's HUD \"{FRESH}\", no other throw's",
             any(r.get("bias") == FRESH for r in rows if r.get("first") and r.get("view") == "blind")
             and all(r.get("bias") != FRESH for r in rows if not r.get("first"))),
            (f"every blind throw's line is the rule's over the throws before it: its lineup named, none once {nadestale.CLEAN} "
             f"landed in a row or its newest miss is over {nadestale.STALE_S / 60:.0f} min old",
             any(r.get("view") == "blind" for r in rows) and not off)]
