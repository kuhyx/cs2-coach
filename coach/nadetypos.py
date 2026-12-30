"""Typos in cs2util's lineup names, fixed (review 1797771266: his molotov HUD named the flash
"Ramp Fash From T Ramp").

tools/lineups_import.py fixes a lineup's name with fix() before its callout is taken from it,
and the book (drills/lineups/) was fixed with it, its ids unchanged. A lineup's label is built
from its name (coach.nadedrill.book_spot), so his older rows carry the old label: coach.nadeplan
reads them through fix() (his stages stay), as the plugin does (NadeDrill Typos.cs, the same
table: tests pin it) where it reads past sessions' rows by label (Bias.cs, Taught.cs).
Whole words, case as written; "Heatshot" (Nuke) may be a name and "TSpawn" is the game's place name (his habits' labels,
coach.nadehabit, carry it): both left as they are.
"""
from __future__ import annotations

import re

TYPOS = {
    "Fash": "Flash", "Smipers": "Snipers", "Tt": "T", "Molotoc": "Molotov", "Molotove": "Molotov",
    "Moloto": "Molotov", "nomal": "normal", "Ccutoff": "Cutoff", "Rretake": "Retake", "Somke": "Smoke",
    "Boilier": "Boiler", "Bnana": "Banana", "Haff": "Half", "Umderpass": "Underpass", "UnderPass": "Underpass",
    "Sapwn": "Spawn", "Lvy": "Ivy", "Conncetor": "Connector", "Bomp": "Bomb", "Troof": "T Roof",
}
WORD = re.compile(r"\b(" + "|".join(TYPOS) + r")\b")


# a lineup whose label changed with its "how" (review 1798456040: thrown standing), so its history stays
RELABELLED = {"T CT Spawn Smoke From Tetris (jumpthrow)": "T CT Spawn Smoke From Tetris (stand still, left click)"}


def fix(text: object) -> object:
    """`text` with every whole-word typo of TYPOS fixed: "Ramp Fash From T Ramp" -> "Ramp Flash From T Ramp";
    anything but a str as it is. A RELABELLED label comes back as today's."""
    if isinstance(text, str):
        text = RELABELLED.get(text, text)
    return WORD.sub(lambda m: TYPOS[m.group(1)], text) if isinstance(text, str) else text
