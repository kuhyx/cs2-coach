"""Getting CS2 onto a drill: pick the map (rotating), build the console command, start or steer CS2.

Split out of coach.practice (file size); practice imports `target` and `launch` as
`_target` / `_launch`, and tests patch `practice._launch`.
"""
from __future__ import annotations

import subprocess

from coach import cs2ctl
from coach.cs2ctl import NETCON_PORT


class PracticeError(Exception):
    """Start/finish refused; .code goes to the UI, .detail is extra data."""

    def __init__(self, code: str, detail: object = None) -> None:
        super().__init__(code)
        self.code, self.detail = code, detail


def _sessions_of(drill: str) -> list[dict]:
    from coach.gui_data import load_tracker  # late: gui_data imports this module
    return [s for s in load_tracker()["sessions"] if s.get("drill") == drill]


def _pick(options: list, drill: str, key: str) -> object:
    """Rotate: the option used least often in this drill's sessions (ties: list order)."""
    used = [s.get(key) for s in _sessions_of(drill)]
    return min(options, key=lambda o: (used.count(o if key == "map" else o.get("id")), options.index(o)))


def target(drill: dict) -> dict:
    """What to load and how to recognise it in GSI: {cmd, map, id, mode, exec, label}."""
    L = drill.get("launch") or {}
    t = {"exec": L.get("exec"), "mode": L.get("mode"), "modes": L.get("modes"), "map": None, "id": None, "cmd": None}
    if L.get("workshop"):
        w = _pick(L["workshop"], drill["id"], "workshop")
        ws = cs2ctl.workshop_state(w["id"])
        name = ws["map"] or w.get("map")
        if not ws["subscribed"] and not ws["map"]:
            cs2ctl.open_workshop_page(w["id"])
            raise PracticeError("subscribe", w["id"])
        if not name:
            raise PracticeError("downloading", w["id"])
        t |= {"map": name, "id": w["id"], "cmd": f"map_workshop {w['id']} {name}"}
    elif L.get("maps"):
        m = _pick(L["maps"], drill["id"], "map")
        t |= {"map": m, "cmd": f"map {m}"}
    return t


def launch(t: dict) -> str:
    """Get CS2 onto the target. Returns how: 'launched', 'netcon' or 'hotkey'."""
    cmds = [t["cmd"]] if t["cmd"] else []
    if cs2ctl.cs2_running():
        if not cmds:
            return "netcon" if cs2ctl.netcon_bind() else "running"
        if cs2ctl.netcon(cmds):
            return "netcon"
        if cs2ctl.switch_map(cmds[0]):  # no netcon on Linux: the bound key runs it
            return "hotkey"
        if not cs2ctl.quit_cs2():  # no CS2 window to press it in: restart CS2 into the drill
            raise PracticeError("restart")  # CS2 would not close
    args = ["steam", "-applaunch", "730", "-netconport", str(NETCON_PORT)]
    if t.get("exec") and cmds:
        cmds.append(f"exec {t['exec']}")  # fallback; netcon runs it again once the map is up
    for c in cmds:
        args += ["+" + c.split()[0], *c.split()[1:]]
    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return "launched"
