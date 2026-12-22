"""The lineups drill's help after an edge landing far off (NadeDrill EdgeHelp.cs, review 1797771266:
on the HE "CT B Site HE From B Window(Ninja)" 4 edge landings came 9.3°, 9.7°, 10.7° and 2.6° off with
help_level null each time; he had only the fix text and went 1° further the wrong way after "aim 9.7°
HIGHER"). Builds on idea 1797596074-3 (help by the size of the miss, coach.nadehelp) and idea
1797711069-2 (over 12° back to the exact angles).

A landed throw graded "edge" (coach.nadeedge; not shown, not target_suspect, not a retest) that leaves
the spot on is helped like a miss of its error, err = hypot(dpitch, dyaw): from FAR_DEG the next try
is on the exact angles (help_level "learn", the view "learn"; no picture, no retest), from SMALL the
aim for 1 s (help_level "fade", the level "fade", the view "nudge") when the ladder's next try would be
blind or test (at the marks or the fading marks he keeps those). It is no miss: the 3-misses-in-a-row
skip does not count it. No new HUD line: the result's "Next: ..." names the help.

The self-test stages TEST, de_dust2's Car Bottom flash thrown straight up (as coach.nadeselfflash's
FACE, it bursts about 180 u off, an edge landing of its 250 u ring) at "aim": its throws are exact,
the bot's view TEST_DEG off in yaw on its first try, so that try's help is "fade", the next "nudge".
"""
from __future__ import annotations

import math

from coach import nadeselfflash

SMALL, FAR_DEG = 6.0, 12.0   # the plugin's Bias.Small, Help.FarDeg
TEST, TEST_DEG = " (edge aim)", 8.0   # the plugin's EdgeHelp.Test, TestDeg
BLIND = ("blind", "test")
VIEW = {"fade": "nudge", "learn": "learn"}


def err(r: dict) -> float | None:
    """The row's aim error at the release in degrees (None: no aim)."""
    dp, dy = r.get("dpitch"), r.get("dyaw")
    return None if dp is None or dy is None else math.hypot(dp, dy)


def of(dpitch: float | None, dyaw: float | None, level: str) -> str | None:
    """EdgeHelp.Of: the help after an edge landing when the ladder's next try is at `level`."""
    e = err({"dpitch": dpitch, "dyaw": dyaw})
    if e is None:
        return None
    return "learn" if e >= FAR_DEG else "fade" if e >= SMALL and level in BLIND else None


def edge(r: dict) -> bool:
    """A landing the help may follow: graded edge, not shown, not suspect, not a retest."""
    return r.get("landed") is True and r.get("grade") == "edge" and not r.get("shown") \
        and not r.get("suspect") and not r.get("retest")


def stage(spots: list[dict]) -> list[dict]:
    """TEST: the map's Car Bottom flash thrown straight up, at aim; none when the map has none."""
    s = next((s for s in spots if s["nade"] == "flashbang" and nadeselfflash.SPOT in s["label"]), None)
    return [{**s, "label": s["label"] + TEST, "stage": "aim", "ang": [nadeselfflash.PITCH, s["ang"][1]]}] if s else []


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows (with "landed"), in order."""
    on = [(a, b) for a, b in zip(rows, rows[1:]) if edge(a) and b.get("label") == a.get("label")
          and not b.get("first") and not b.get("retest")]   # the spot stayed on
    helped = [(a, b) for a, b in on if a.get("help_level") is not None]
    staged = [(a, b) for a, b in helped if str(a.get("label")).endswith(TEST) and a.get("first")]
    return [(f"an edge landing {SMALL:.0f}° off or more got help by its error (fade under {FAR_DEG:.0f}°, the aim for 1 s next; "
             "learn from it), the next try had it; no other landing had help_level",
             bool(staged) and all(a["help_level"] == "fade" and b.get("level") == "fade" for a, b in staged)
             and all(a["help_level"] == of(a.get("dpitch"), a.get("dyaw"), "blind") and b.get("view") == VIEW[a["help_level"]]
                     for a, b in helped)
             and all(a.get("help_level") == "learn" for a, _ in on if (err(a) or 0) >= FAR_DEG)
             and all(a.get("help_level") == "fade" for a, b in on if SMALL <= (err(a) or 0) < FAR_DEG and a.get("level") in BLIND)
             and all(r.get("help_level") is None for r in rows if r.get("landed") and not edge(r))),
            ("an edge landing's help was no miss: its spot's next try started no miss run (MissRun) and moved no level down to the marks",
             bool(staged) and all(b.get("level") != "hints" for _, b in helped))]
