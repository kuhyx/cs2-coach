"""A rushed throw in the lineups drill is no aim error (review 1797759620: 3 of 10 flash misses were
27.5° off after 1.86 s, 18° off after 1.5 s and 57° off after 3.0 s; the last two in the final 20 s of
the block, each blinded him 3.5 and 5 s; the "rushed" field was empty on all 140 rows).

A throw that lands right is never judged by how fast it was thrown (kuhy, 2026-12-20: "the flashes are
supposed to be thrown fast, who cares how much time I took to throw them if I did them correctly and hit
the spot", then "OVER 3 SECONDS? thats crazy, I would expect a rushed flash to be i dunno maybe 1 second
at most"): only a miss released within SECS (1 s) of reaching the spot may be called rushed.

The plugin (NadeDrill Rush.cs) marks a miss released under SECS after its start with an aim error
(hypot(dpitch, dyaw)) over DEG: its row says "rush": true. A rushed throw is no part of his aim: not
his blind throws (coach.nadebias: no bias line, no NEW PICTURE), not a lineup's misses or landed aims
(coach.nadeaim: no SAME MISS, its ranges; coach.nadeedge). The HUD's result line says "RUSHED: 1.5 s on
the spot, 18° off: set the crosshair, then click" in place of the result's text. No rep starts with
under MIN_LEFT_S on the clock: the session ends "timeup", the HUD says "time up". The review's
throws() lists the rushed ones (evidence()) and leaves them out of the mean aim error.

Self-test: stage() is a copy of the first spot whose first and later blind tries the plugin throws
0.55 s in, 20° off (Rush.Test); the bot's other throws come at 0.7 s, so the plugin's test limit is
TEST_SECS. Its rows are all rushed, none says same_miss, none is in the bias count (the bias line it shows
is the earlier throws': nadebias.checks pins it).
"""
from __future__ import annotations

import math

SECS, DEG, MIN_LEFT_S, TEST_SECS = 1.0, 12.0, 20.0, 0.65   # the plugin's Rush.Secs, Deg, MinLeftS, TestSecs
RUSH = " (rushed)"   # the staged copy's label ends so (Rush.Test)


def stage(first: dict) -> dict:
    """The first spot again, its blind throws rushed and off."""
    return {**first, "label": first["label"] + RUSH}


def rush(r: dict) -> bool:
    """The row is a rushed throw (the plugin's "rush")."""
    return r.get("rush") is True


def evidence(rows: list[dict]) -> dict:
    """The review's: each rushed throw (label, secs, error in degrees, its result)."""
    got = [{"label": r.get("label"), "secs": r.get("secs"), "err_deg": round(math.hypot(r["dpitch"], r["dyaw"]), 1),
            "result": r.get("result")} for r in rows if rush(r)]
    return {"rushed_throws": got, "rushed_note": f"released within {SECS:g} s on the spot, over {DEG:.0f}° off: not aim errors, "
                                                f"left out of the aim means and the bias"} if got else {}


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the plugin's throw rows (with "landed"), in order."""
    own = [r for r in rows if str(r.get("label")).endswith(RUSH) and r.get("how") != "stuck"]
    rushed = [r for r in rows if rush(r)]
    off = [r for r in rows if r.get("how") != "stuck" and (r.get("secs") or 99) < TEST_SECS
           and isinstance(r.get("dpitch"), (int, float)) and math.hypot(r["dpitch"], r["dyaw"] or 0) > DEG]
    return [("a throw under the limit and over 12° off was a rushed throw: \"rush\" on its row and on no other, no SAME MISS (its bias line is checked with the bias ones)",
             bool(rushed) and len(rushed) == len(off) and all(r in off for r in rushed)
             and all(str(r.get("label")).endswith(RUSH) and r.get("same_miss") is None for r in rushed)
             and not any(r.get("rush") for r in rows if r.get("landed"))),   # never a throw that landed
            ("the rushed spot's repeated misses at one burst were no SAME MISS",
             sum(r.get("result") == "missed" for r in rushed) >= 2
             and len({r.get("spot") for r in own}) == 1 and all(r.get("same_miss") is None for r in own))]
