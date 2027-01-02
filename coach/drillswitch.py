"""The features of a drill he can switch off and on from game chat, live (plugins/DrillCore/Switch.cs).

kuhy, 2027-01-02, mid peeks drill: "the hint is useless drop it completely", "make it so you CAN switch it off mid
drill", "switch any feature off", then "I want it built". put() writes <drill folder>/switches.json ({name: false}
for each one off); the plugin reads it within a second and _d.On("<name>") is false from then on, in the next
sessions too, until he turns it on again. asked(): "hints off" and the like need no Claude. Never a switch: an enemy's 100
HP, armor and helmet, or his own 1 HP (NEVER).
A new one: the name here with its words and one line on what happens with it off, On("<name>") in the plugin
(tests/test_drillswitch.py holds the two together).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

FILE = "switches.json"
NEVER = ("Every enemy always has 100 HP, armor and a helmet and he always has 1 HP: his own rule, no switch and no change "
         "ever weakens that. ")
REVIEW = "Rows' switched_off: he dropped these, never bring them back. "
# PeekReplay: name -> (the words he may use for it, what the drill does with it off)
PEEKS: dict[str, tuple[tuple[str, ...], str]] = {
    "hints": (("hint", "marks", "mark"), "no green and red marks after losses on a spot, and no win is refused for them"),
    "second_enemy": (("two enemies", "other enemy", "second bot"), "only the killer comes, no second enemy"),
    "moving": (("moving shot", "moving shots"), "a win with the first shot on the move counts"),
    "slow_trigger": (("slow", "trigger"), "a win counts however long after seeing him the first shot came"),
    "slow_followup": (("followup", "follow up"), "a win counts however late the second shot came after a head hit"),
    "exposed": (("scope",), "a win counts however long he stood in a sniper's view"),
    "burst": (("moving burst",), "moving during the burst never costs a win"),
    "counter_strafe": (("counterstrafe", "counter"), "a swing win counts without a counter-strafe"),
    "spray": (("spray limit", "spray miss"), "a rep no longer ends after 5 or 8 missed bullets"),
    "pistol_spam": (("spam", "pistol"), "a rep no longer ends on fast pistol taps at range"),
    "stay_after_miss": (("stayed after miss", "stay"), "a rep no longer ends for staying in view after a missed sniper shot"),
    "slow_start": (("timeout",), "a sniper's spot no longer ends early when he has not fired"),
    "timing": (("varied timing", "random timing"), "the killer always comes exactly as in the match, no varied timing"),
    "stop_check": (("check",), "no more reps that make him stand still first"),
    "parking": (("park", "parked"), "no spot is set aside after many losses, and parked ones come back"),
    "off_script": (("offscript",), "a duel fought away from the usual place counts as it ended"),
}
SWITCHES: dict[str, dict[str, tuple[tuple[str, ...], str]]] = {"peeks": PEEKS}
FILLER = {"turn", "switch", "the", "please", "put", "claude", "dear", "all"}


def names(drill: str) -> dict[str, tuple[tuple[str, ...], str]]:
    return SWITCHES.get(drill, {})


def off(folder: Path) -> list[str]:
    """What is off in the drill's folder now."""
    try:
        d = json.loads((folder / FILE).read_text())
    except (OSError, ValueError):
        return []
    return sorted(k for k, v in d.items() if v is False) if isinstance(d, dict) else []


def put(drill: str, folder: Path, want: object) -> dict[str, bool]:
    """Switch the known names of `want` ({name: on}) in the folder's file; those it knew."""
    ok = {k: v for k, v in want.items() if k in names(drill) and isinstance(v, bool)} if isinstance(want, dict) else {}
    if ok:
        now = (set(off(folder)) | {k for k, v in ok.items() if not v}) - {k for k, v in ok.items() if v}
        part = folder / (FILE + ".part")  # the plugin must never read half a file
        part.write_text(json.dumps({k: False for k in sorted(now)}))
        part.replace(folder / FILE)
    return ok


def asked(drill: str, text: object) -> dict[str, bool]:
    """{name: on} when his whole line is a switch and off or on ("hints off", "turn off the slow trigger"), else {}."""
    words = [w for w in re.findall(r"[a-z]+", str(text or "").lower()) if w not in FILLER]
    way = [w for w in words if w in ("on", "off")]
    what = " ".join(w for w in words if w not in ("on", "off"))
    if len(way) != 1 or words.index(way[0]) not in (0, len(words) - 1):
        return {}
    for name, (others, _) in names(drill).items():
        if what in (name.replace("_", " "), *others):
            return {name: way[0] == "on"}
    return {}


def said(done: dict[str, bool]) -> str:
    """His chat's answer to a switch: one short sentence."""
    return ", ".join(f"{k.replace('_', ' ')} {'on' if v else 'off'}" for k, v in done.items()).capitalize() + "."


def rule(drill: str, folder: Path) -> str:
    """The switches, for the prompt of the Claude that answers him."""
    ls = "; ".join(f"{k} (off: {what})" for k, (_, what) in names(drill).items())
    return (f"Switches of this drill, live within a second and kept until he turns them on again: {ls}. Off now: "
            f"{', '.join(off(folder)) or 'none'}. " if ls else "This drill has no switches yet. ") + NEVER

