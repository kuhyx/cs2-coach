"""An edge landing with the aim right says where he stood (NadeDrill EdgeStood.cs; review 1797771266:
Close & Fence's test throw had dpitch 0.0 and dyaw 0.2, inside his landed box, and landed 94.7 u off
as an edge with an empty second line). Builds on coach.nadestand (the why's "STOOD 20 u AHEAD of the
spot ring", feet over SAY u off the spot, the row's "stand_off").

An edge landing whose aim is right, both axes inside the box of its lineup's centred landings
(coach.nadebox, CENTRED_MIN or more), or with fewer within MIN of the book angle on both, and whose
feet were over SAY u off says "aim was right, STOOD 20 u AHEAD of the spot ring" (its "edge"; the
result line above says "EDGE · 95 off"), before the near-miss line. The rows have no move nor yaw:
line() takes any lineup and the row's own direction words when they read as StandOff.Text's.

The self-test moves the bot TEST_LEFT u left before the release of the straight-up flash copy's
(coach.nadeselfflash FACE, about 178 u off with the aim exact) retest, checks().
"""
from __future__ import annotations

import re

from coach import nadestand
from coach.nadeselfflash import FACE

RIGHT = "aim was right, "
SAY, MIN = 8.0, 0.5         # the plugin's StandOff.Say, Edge.Min
OK = "height OK · side OK"  # StandOff.Ok
FORM = re.compile(r"aim was right, STOOD \d+ u (LEFT|RIGHT|AHEAD|BACK)( / \d+ u (AHEAD|BACK))? of the spot ring")
SAID = re.compile(r"aim was right, STOOD (39|40|41) u LEFT of the spot ring")


def aim_right(box: str | None, aim: tuple[float, float]) -> bool:
    """EdgeStood.AimRight: `box` the centred box's fix (coach.nadebox; None: too few, the book angle's)."""
    return box == OK if box else max(abs(aim[0]), abs(aim[1])) <= MIN


def line(r: dict, box: str | None, aim: tuple[float, float]) -> str | None:
    """An edge row's expected "edge" when its aim was right and its feet off (None: not so): its own
    line when it reads as one, else the form (never a row's line)."""
    if not aim_right(box, aim) or (nadestand.off(r) or 0.0) <= SAY:
        return None
    e = str(r.get("edge"))
    return e if FORM.fullmatch(e) else RIGHT + "STOOD <n> u <way> of the spot ring"


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows, in order."""
    face = next((r for r in rows if str(r.get("label")).endswith(FACE) and r.get("retest") and r.get("land")), {})
    return [((f"an edge landing with the aim right, thrown {nadestand.TEST_LEFT:.0f} u left of the spot (the face flash's retest), "
              "said so (\"aim was right, STOOD 40 u LEFT of the spot ring\"), stand_off on its row"),
             face.get("grade") == "edge" and bool(SAID.fullmatch(str(face.get("edge"))))
             and abs((nadestand.off(face) or 0.0) - nadestand.TEST_LEFT) < 2.0)]
