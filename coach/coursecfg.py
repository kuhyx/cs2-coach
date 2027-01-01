"""The drill's cfg again, once he is on the drill map.

The Workshop prefire course runs its own maps/config.cfg after CS2's map-load hook, and that sets
mp_free_armor 1: a vest and no helmet, so 55 of 70 deaths on 2026-12-30 were one M4A1-S headshot from
100 HP. cfg/prefire.cfg must therefore run after the map is up. Linux CS2 opens no netcon, so the
coach presses the key bound to cs2coach_next.cfg (cs2ctl.switch_map) for the cfgs in AFTER_MAP.
"""
from __future__ import annotations

from coach import cs2ctl

AFTER_MAP = ("prefire",)  # cfgs whose settings the map itself overrides on load
SETTLE = 20.0             # s after the start: a post from the map being left must not press early


def send(a: dict, t: float) -> bool:
    """Run the session `a`'s cfg in his CS2 (`t`: the on-target GSI post's time). False: try again."""
    name = a["exec"]
    if name not in AFTER_MAP:
        return cs2ctl.netcon([f"exec {name}"])
    if t - a["started"] < SETTLE:
        return False
    return cs2ctl.netcon([f"exec {name}"]) or cs2ctl.switch_map(f"exec {name}")
