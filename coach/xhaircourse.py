"""Crosshair height prefire: the Workshop prefire courses (Mirage Prefire 3267302800 and its siblings).

kuhy, 2026-12-30: "instead of doing whatever it is doing it should in my opinion just use existing "map prefire"
maps ... with hardcoded bot positions". The course is the author's, laid over Valve's map in kuhy's own CS2:
4 stages of BOTS bots each on fixed spots, he walks in and prefires them, they shoot back. Its script says
each stage's end in chat, which CS2's server log keeps (cfg/coachlog.cfg), between the hits and kills:

  L 12/14/2026 - 20:57:31: "kuhy<0><[U:1:1]><TERRORIST>" say "1: A-SITE Complete"
  L 12/14/2026 - 20:57:31: "kuhy<0><[U:1:1]><TERRORIST>" say "Time: 01:02:37"      (min:s:1/100)
  L 12/14/2026 - 20:57:31: "kuhy<0><[U:1:1]><TERRORIST>" say "Deaths: 0"

A stage is clean with no death and the first hit on the head for at least HEAD_FIRST of its bots: the crosshair
was at head height before the shot. Only runs with shooting bots count (coach.xhairfire: his run of 2026-12-14,
10, 10, 10 and 11 of 12 head first and one death, was against silent ones and does not). `clean_stages`
is the most clean stages in one run of the course; a stage whose number does not rise starts the next run.
Lives, bot spots and `head_first_pct` (over all kills) are coach.xhairlives.
"""
from __future__ import annotations

import re
from pathlib import Path

from coach import gamelog, xhairfire, xhairlives

BOTS = 12        # bots in a stage
HEAD_FIRST = 11  # of them, first hit on the head, for a clean stage
SLACK = 1.5      # s: the log's clock has whole seconds

_SAY = re.compile(r'" say "(?:(\d+): (.+) Complete|Time: (\d+):(\d+):(\d+)|Deaths: (\d+))"\s*$')


def stages(paths: list[Path], wins: list[tuple[float, float]]) -> tuple[list[dict], int]:
    """The stages he finished inside the drill windows, in order, and how many bots he killed."""
    out: list[dict] = []
    heads: list[bool] = []           # per kill since the last stage's end: was its first hit on the head
    first: dict[str, bool] = {}      # bot -> its first hit was on the head
    kills = 0
    for p in paths:
        for ln in p.read_text(errors="replace").splitlines():
            if not (at := gamelog.line_time(ln)) or not any(a - SLACK <= at <= b + SLACK for a, b in wins):
                continue
            if m := _SAY.search(ln):
                n, name, mins, secs, cs, deaths = m.groups()
                if n:
                    # the last BOTS kills: a stage begun, restarted (Z) and then finished has more
                    out.append({"t": at, "n": int(n), "stage": name, "head_first": sum(heads[-BOTS:]),
                                "secs": None, "deaths": None})
                    heads, first = [], {}
                elif out and deaths:
                    out[-1]["deaths"] = int(deaths)
                elif out and mins:
                    out[-1]["secs"] = round(int(mins) * 60 + int(secs) + int(cs) / 100, 2)
                continue
            e = gamelog.parse_line(ln)
            if e is not None and e.kind == "kill" and not e.mine:
                first = {}  # his death restarts the stage: its bots are unhit again
            if e is None or not e.mine:
                continue
            if e.kind == "hit":
                first.setdefault(e.victim, e.hitgroup == "head")
            elif e.kind == "kill":
                heads.append(first.pop(e.victim, e.headshot))
                kills += 1
    return out, kills


def clean(s: dict) -> bool:
    return s["deaths"] == 0 and s["head_first"] >= HEAD_FIRST


def score(paths: list[Path], wins: list[tuple[float, float]]) -> dict:
    done, kills = stages(paths, wins)
    runs: list[list[dict]] = []
    for s in done:
        if not runs or s["n"] <= runs[-1][-1]["n"]:
            runs.append([])
        runs[-1].append(s)
    fire = xhairfire.judge(runs, xhairfire.shots_on_me(paths, wins), clean)
    return {**fire, "clean_stages": fire["clean_stages"] if kills else None, "kills": kills, "runs": len(runs),
            "stages": [s | {"clean": clean(s)} for s in done],
            **xhairlives.read(paths, wins)}  # per life and bot spot, head_first_pct over all kills
