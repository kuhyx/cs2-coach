"""Recoil Master: three keys hand him the AK-47, M4A4 or M4A1-S where he stands (idea 1797789708-1;
review 1797789708: switching to the M4A4 at the rack took about 56 s, t 931 to 987, and picked up a
Nova, a Bizon and an AWP on the way).

coach.rmspawn.arm() adds these lines to the map's user hook (recoil_master/userconfig.cfg, run after
the map's own cfg, which sets sv_cheats 1): each key runs an alias that drops the primary (slot1,
then drop) and gives and takes the rifle. The keys are ones neither CS2's defaults, his own binds nor
any other drill use (Scroll Lock is the coach's, F6 to F11 the drills' and the demo clips'). A bind
outlives the map in his key file, so it runs an alias, which only this hook defines and which is gone
once CS2 restarts. Nothing shows on the HUD: the keys are named in his console when the map loads.
"""
from __future__ import annotations

from coach import rmladder as R

KEYS = ("INS", "HOME", "PGUP")  # AK-47, M4A4, M4A1-S: R.GUNS order


def alias(g: str) -> str:
    """The alias name for a ladder gun, e.g. "cs2coach_rm_ak47"."""
    return f"cs2coach_rm_{g}"


def cfg() -> str:
    """The hook's lines: one alias and one bind per rifle, then the console line naming them."""
    out = []
    for k, (g, _) in zip(KEYS, R.GUNS):
        w = f"weapon_{g}"
        out += [f'alias {alias(g)} "slot1; drop; give {w}; use {w}"', f'bind "{k}" "{alias(g)}"']
    names = ", ".join(f"{k} = {n}" for k, (_, n) in zip(KEYS, R.GUNS))
    return "\n".join(out + [f'echo "[cs2-coach] Recoil Master: {names}"']) + "\n"
