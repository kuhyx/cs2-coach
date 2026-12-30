"""Recoil Master: one key sets the board's mode, dot and impacts to the rung to do (idea 1798651269-4).

Review 1798651269: the map never prints those three, so all 76 logged sprays had them empty and the rung
was a guess, and he had to turn away from the target to shoot buttons. The buttons are map entities that
obey `ent_fire` (sv_cheats 1 is the map's own). END (free in CS2's defaults, his binds and the coach's)
runs an alias pair from the map's user hook, as the gun keys do (coach.rmkeys): the press reads CFG again,
which coach.rmspawn rewrites after each clear, the release runs the alias CFG defines (in one alias `exec`
comes too late, the old one ran). CFG clears the lights, lights the rung's two, sets the pattern, the dot
and the impacts. Bullet time and hints stay his. Nothing shows in game but a console line at the map's load.
Tested on our test server on 2026-12-30: all six steps set the board; with no player in it the tag stays 0.

A mode here, in a row and in the log's tag is the board's button from the left, not the number in the
ladder's words (idea 1798655993-3). The map's own entities and hints: button 1 (pattern value 0) is FULL
PATTERN, 2 (value 1) SINGLE, 3 (value 2) SINGLE + NEXT 2. His rule names the whole pattern "mode 3" and
goes harder to "mode 2", then "mode 1": whole, next two, single. Until then END lit button 3 for the whole
pattern, and his stills (review 1798655993 f08.jpg: first MODE, third SIZE, the whole path) showed it.

The proof: the last thing sent, the same way as the settings, is the server's `sv_tags`, a cvar CS2's log
prints on each change (`sv_tags 0` first, or the same rung twice prints once):

  L 12/30/2026 - 18:58:01: server_cvar: "sv_tags" "cs2coach_m3d2i0"

Only that line says he pressed it and the server took it. fill() gives a spray its settings when the
press came before its mouse1 hold and nothing else since could have changed the board: a new round (a map
load too), or any mouse1 hold the map did not print with a hit (a button shot, a miss). Else they stay
None and the spray is judged as without the key. A press arms the next clear, as a shot at the board
does; a spray on another step's settings neither clears the rung nor is its best (coach.rmladder.walk).
"""
from __future__ import annotations

import re
import time
from pathlib import Path

from coach import gamelog
from coach import rmladder as R

KEY = "END"
CFG = "cs2coach_board.cfg"
# R.STEPS as the board's buttons from the left (mode, dot, impacts). His mode 3 -> 2 -> 1 is button 1 -> 3 -> 2.
STEPS = ((1, 3, 1), (1, 3, 0), (1, 2, 0), (1, 1, 0), (3, 1, 0), (2, 1, 0))
BTN = "@rm.menu.btn.map.ghosthair_"

_TAGS = re.compile(r'server_cvar: "sv_tags" "(.*)"$')
_SET = re.compile(r"cs2coach_m(\d)d(\d)i(\d)$")

Hold = tuple[float, float]


def hook() -> str:
    """The map's user hook: the key, and the console line naming it."""
    return (f'alias +cs2coach_rm_board "exec {CFG.removesuffix(".cfg")}"\nalias -cs2coach_rm_board "cs2coach_rm_go"\n'
            f'bind "{KEY}" "+cs2coach_rm_board"\necho "[cs2-coach] Recoil Master: {KEY} = the board on your rung"\n')


def cfg(step: int) -> str:
    """CFG for a rung's step: aliases only, cs2coach_rm_go runs them (the map counts modes and dots from 0)."""
    mode, dot, imp = STEPS[step]
    parts = (f"sv_tags 0; ent_fire {BTN}mode.*_branch SetValueTest 0; ent_fire {BTN}size.*_branch SetValueTest 0",
             f"ent_fire {BTN}mode.{mode}_branch SetValueTest 1; ent_fire {BTN}size.{dot}_branch SetValueTest 1",
             f"ent_fire @rm.pattern_settings.value SetValue {mode - 1}; ent_fire @rm.ghosthair.sizeset.value SetValue {dot - 1}",
             f"ent_fire @rm.menu.btn.cvar.show_impacts_branch SetValueTest {imp}; ent_fire @servercommand Command cs2coach_rm_tag")
    out = [f"// written by cs2-coach (coach.rmboard): {R.STEPS[step]}", f"alias cs2coach_rm_tag sv_tags cs2coach_m{mode}d{dot}i{imp}"]
    out += [f'alias cs2coach_rm_b{i} "{p}"' for i, p in enumerate(parts, 1)]
    return "\n".join(out + [f'alias cs2coach_rm_go "{"; ".join(f"cs2coach_rm_b{i}" for i in range(1, len(parts) + 1))}"']) + "\n"


def write(c: Path | None, cl: dict[str, int] | None) -> None:
    """CFG in his cfg folder c, for the rung to do with cl cleared (coach.rmgun.load), if it changed."""
    if c is None or not c.is_dir() or not cl or (g := R.current(cl)) is None:
        return
    f, text = c / CFG, cfg(R.rung(R.at(g, cl.get(g, 0)))[3])
    if not f.exists() or f.read_text() != text:
        f.write_text(text)


def presses(paths: list[Path], lo: float, hi: float) -> list[tuple[float, dict | None]]:
    """(t, the settings a press put on the board, or None: unknown from here on) from lo to hi, in time
    order; a line in two files (X.log and X_001.log) once. Also between the session's windows: a map load."""
    seen: dict[tuple[float, str], None] = {}
    for p in paths:
        try:
            text = p.read_text(errors="replace")
        except OSError:
            continue
        for ln in text.splitlines():
            if "sv_tags" not in ln and gamelog._ROUND not in ln or not (m := gamelog._LINE.match(ln.strip())):
                continue
            v = _TAGS.match(m.group(7))
            mo, dd, yy, hh, mi, ss = (int(x) for x in m.groups()[:6])
            t = time.mktime((yy, mo, dd, hh, mi, ss, 0, 0, -1))
            if lo - 1 <= t <= hi:
                seen.setdefault((t, v.group(1) if v else ""))
    out = []
    for t, tag in sorted(seen, key=lambda x: x[0]):
        s = _SET.match(tag)
        out.append((t, {"mode": int(s[1]), "size": int(s[2]), "impacts": s[3] == "1"} if s else None))
    return out


def _hold(r: dict, hs: list[Hold]) -> Hold | None:
    """The mouse1 hold coach.rmladder.rows took for this printed spray."""
    near = [(abs(b - r["t"] - 0.5), (a, b)) for a, b in hs if round(b - a, 2) == r.get("hold_s")]
    return min(near)[1] if near else None


def fill(rs: list[dict], hs: list[Hold], wins: list[tuple[float, float]]) -> list[dict]:
    """rs with each press as a row (fired 0: it arms the next clear), and the sprays' settings where known."""
    lo, hi = min(a for a, _ in wins), max(b for _, b in wins)
    ps = presses(R.log_files(lo - 60), lo, hi)
    own = [_hold(r, hs) for r in rs]
    hit = {h for r, h in zip(rs, own) if h and r.get("in")}
    for r, h in zip(rs, own):
        before = [p for p in ps if h and p[0] <= h[1]]
        if not h or not before or before[-1][1] is None:
            continue
        t, put = before[-1]
        if t + 1 <= h[0] and not any(b > t and a < h[0] and (a, b) not in hit for a, b in hs):  # the log's 1 s clock
            r |= put
    return sorted(rs + [{"t": t, "of": 0} | put for t, put in ps if put], key=lambda r: r["t"])


def other(row: dict, step: int) -> bool:
    """A setting of the spray is known, and it is not this step's."""
    return any(row.get(k) not in (None, v) for k, v in zip(("mode", "size", "impacts"), STEPS[step]))
