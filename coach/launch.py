"""Getting CS2 onto a drill: pick the map (rotating), build the console command, start or steer CS2.

Split out of coach.practice (file size); practice imports `target` and `launch` as
`_target` / `_launch`, and tests patch `practice._launch`.
"""
from __future__ import annotations

import shutil
import subprocess
import threading
import time

from coach import cs2ctl, peekserver, serverdrills
from coach.cs2ctl import NETCON_PORT
from coach.paths import ROOT

CONNECT_DELAY = 20.0  # s after the CS2 window appears: the main menu must be up for a connect

# CS2 game_type / game_mode pairs, for drills that load a map in a given mode.
GAME_MODES = {"casual": (0, 0), "competitive": (0, 1), "deathmatch": (1, 2)}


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


def cfg_ready(name: str) -> bool:
    """`name`.cfg is in CS2's cfg folder, copied there from data/*/ if only the repo has it
    (data/peeks/ is written by ingest). No CS2 install: True, the launch reports that."""
    d = cs2ctl.cfg_dir()
    if d is None or not d.is_dir():
        return True
    dest = d / f"{name}.cfg"
    src = next(iter(sorted(ROOT.glob(f"data/*/{name}.cfg"))), None)
    if src and (not dest.exists() or dest.stat().st_mtime < src.stat().st_mtime):
        shutil.copy2(src, dest)
    return dest.exists()


def target(drill: dict, server: bool = True) -> dict:
    """What to load and how to recognise it in GSI: {cmd, map, id, mode, exec, label}.
    A drill with launch.server (coach.serverdrills: replayed peeks, ...) uses the local
    dedicated server when it can (`server`); then t["server"] is the drill id. Otherwise
    its console version (e.g. coach.setups' cfgs) is the fallback."""
    L = drill.get("launch") or {}
    t = {"exec": L.get("exec"), "mode": L.get("mode"), "modes": L.get("modes"), "map": None, "id": None, "cmd": None}
    if L.get("maps") and server and L.get("server") and (sd := serverdrills.get(drill["id"])) \
            and (rmaps := sd.maps(L["maps"])) and peekserver.usable(sd.id):
        # A server drill: the local dedicated server runs the map, the client connects to it.
        # It comes first: the workshop map or console cfg below is its fallback.
        m = _pick(rmaps, drill["id"], "map")
        cmd = peekserver.connect_cmd()
        if sd.client_cfg:
            cfg_ready(sd.client_cfg)  # the plugin's key binds (peeks: F6/F7)
            cmd = f"exec {sd.client_cfg}; {cmd}"
        return t | {"map": m, "server": sd.id, "exec": None, "mode": None, "cmd": cmd}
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
        maps = L["maps"]
        if "{map}" in (t["exec"] or ""):  # per-map cfg, e.g. "cs2coach_peeks_{map}": maps that have one
            maps = [m for m in maps if cfg_ready(t["exec"].replace("{map}", m))]
            if not maps:
                raise PracticeError("nocfg", t["exec"])
        m = _pick(maps, drill["id"], "map")
        t |= {"map": m, "cmd": f"map {m}"}
        if t["exec"]:
            t["exec"] = t["exec"].replace("{map}", m)
    # Official maps load in the drill's mode (deathmatch), else casual: CS2 keeps the last
    # game_type/game_mode, so a lineup drill after deathmatch would otherwise be deathmatch.
    mode = L.get("mode") or ("casual" if L.get("maps") and not t["id"] else None)
    if t["cmd"] and mode in GAME_MODES:
        gt, gm = GAME_MODES[mode]
        t["cmd"] = f"game_type {gt}; game_mode {gm}; {t['cmd']}"
    return t


def commands(cmd: str | None) -> list[str]:
    """`a; b; c` as console commands, one each."""
    return [c.strip() for c in (cmd or "").split(";") if c.strip()]


def _steam_url(url: str) -> None:
    subprocess.Popen(cs2ctl.steam([url]), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def _connect_when_up(url: str, timeout: float = 240.0) -> None:
    """Once CS2's window is up (and a little later, for the main menu), join via Steam. Shown
    or not: i3 opens CS2 on its own workspace, and the join must not wait for kuhy to look."""
    end = time.time() + timeout
    while time.time() < end:
        if cs2ctl.cs2_window(visible=False):
            time.sleep(CONNECT_DELAY)
            _steam_url(url)
            return
        time.sleep(2)


def launch_server(t: dict) -> str:
    """A server drill: join the local server. CS2 ignores `+connect` at launch and a key press
    in the main menu, so Steam's connect URL does it (live-tested): at once if CS2 runs,
    else after starting CS2 with the plugin's key cfg."""
    url = peekserver.connect_url()
    if cs2ctl.cs2_running():
        _steam_url(url)
        return "steam"
    cfg = serverdrills.DRILLS[t["server"]].client_cfg
    args = ["-applaunch", "730", "-netconport", str(NETCON_PORT), *(["+exec", cfg] if cfg else [])]
    subprocess.Popen(cs2ctl.steam(args), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    threading.Thread(target=_connect_when_up, args=(url,), daemon=True).start()
    return "launched"


def launch(t: dict) -> str:
    """Get CS2 onto the target. Returns how: 'launched', 'netcon', 'hotkey' or 'steam'."""
    if t.get("server"):
        return launch_server(t)
    cmds = commands(t["cmd"])
    if cs2ctl.cs2_running():
        if not cmds:
            return "netcon" if cs2ctl.netcon_bind() else "running"
        if cs2ctl.netcon(cmds):
            return "netcon"
        if cs2ctl.switch_map("\n".join(cmds)):  # no netcon on Linux: the bound key runs it
            return "hotkey"
        if not cs2ctl.quit_cs2():  # no CS2 window to press it in: restart CS2 into the drill
            raise PracticeError("restart")  # CS2 would not close
    args = ["-applaunch", "730", "-netconport", str(NETCON_PORT)]
    if t.get("exec") and cmds:
        cmds.append(f"exec {t['exec']}")  # fallback; netcon runs it again once the map is up
    for c in cmds:
        args += ["+" + c.split()[0], *c.split()[1:]]
    subprocess.Popen(cs2ctl.steam(args), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return "launched"
