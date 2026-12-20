"""Timings drill: one big sentence on the HUD (plugins/TimingsDrill/TimingsDrill.Big.cs, DrillCore Sentence.cs).

kuhy, 2026-12-20: "there should be at most one sentence at all times in ALL DRILLS EVERYWHERE, and the font size
should be MUCH BIGGER, see how trade your mate managed that" (the trade drill's idea 1797711430-3). The plugin shows
one short sentence at a time in big text under the crosshair: "Run to Long Doors in 3", "GO", "Run to Long Doors",
then the result's first line (one word and one number: "ON PACE 4.1s", "SLOW +1.2s", "TIME OUT"; a run he never
moved in: "You didn't move: this run again"). The route, run, par, match best, on pace and time left lines and the
result's detail go to his console. Every run row logs "hud_lines" (the most lines the HUD showed since the last run:
exactly 1) and "hud_result" (the result's sentence, one line).
"""
from __future__ import annotations

import re

AGAIN = "You didn't move: this run again"
AFK = "Stopped: you didn't move twice"
CHECK = "the HUD held one sentence at a time (hud_lines 1) and each result was one short line"

RESULTS = {"on pace": re.compile(r"ON PACE \d+\.\d+s"), "slow": re.compile(r"SLOW \+\d+\.\d+s"), "timeout": re.compile(r"TIME OUT"),
           "no_move": re.compile(f"{re.escape(AGAIN)}|{re.escape(AFK)}|Session over: \\d+/\\d+ on pace")}


def said(r: dict) -> bool:
    """A run row's result sentence: one line, the one its result puts on the HUD."""
    pat = RESULTS.get(r.get("result", ""))
    return pat is not None and isinstance(r.get("hud_result"), str) and pat.fullmatch(r["hud_result"]) is not None


def one_sentence(r: dict) -> bool:
    """A run row of the one-sentence HUD: one line at most since the last run, its result one short line."""
    return r.get("hud_lines") == 1 and said(r)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    runs = [r for r in reps if "ok" in r]
    return [(CHECK, bool(runs) and all(one_sentence(r) for r in runs))]
