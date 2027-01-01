"""Did the bots shoot in a run of the prefire course? Only such a run counts for the gate.

The course has a silent mode: three buttons on the course's wall (not the radio, Z) set the bots to Safe
(custom_bot_difficulty 0: they never attack), Medium (1: after 2 s in sight) or Expert (3: after 1 s). CS2's
server log names neither the button nor the setting, so the proof is a bot hit or kill on him. A run with none
does not count, even a flawless one with the bots firing: the log cannot tell it from a silent one.

His finished run of 2026-12-14 had no such line in any stage; 12 s after it ended the bots shot.

The ladder: stage 1 in Safe mode until WARM of its bots are head first, then Medium for the rest.
"""
from __future__ import annotations

import re
from pathlib import Path

from coach import gamelog

WARM = 11        # head first in a silent stage 1: on to bots that shoot
SLACK = 1.5      # s: the log's clock has whole seconds
_ON_ME = re.compile(r'<BOT><[^>]*>" \[[^\]]*\] (?:attacked|killed) "[^"]*<\[U:')


def shots_on_me(paths: list[Path], wins: list[tuple[float, float]]) -> list[float]:
    """When a bot hit or killed him inside the drill windows."""
    return [at for p in paths for ln in p.read_text(errors="replace").splitlines()
            if _ON_ME.search(ln) and (at := gamelog.line_time(ln))
            and any(a - SLACK <= at <= b + SLACK for a, b in wins)]


def judge(runs: list[list[dict]], shots: list[float], clean) -> dict:
    """The runs with whether their bots shot, the clean stages that count, and the ladder's next step.

    A run's shots are those after the run before it ended and up to its own last finished stage."""
    rows, since = [], float("-inf")
    for r in runs:
        end = r[-1]["t"]
        rows.append({"bots_fire": any(since < t <= end for t in shots),
                     "clean": sum(clean(s) for s in r), "stages": len(r)})
        since = end
    warmed = any(s["n"] == 1 and s["head_first"] >= WARM
                 for r, row in zip(runs, rows) if not row["bots_fire"] for s in r)
    return {"clean_stages": max((row["clean"] for row in rows if row["bots_fire"]), default=0),
            "run_list": rows, "next_mode": "Medium" if warmed or shots else "Safe"}
