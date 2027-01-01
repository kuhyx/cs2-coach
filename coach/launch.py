"""Getting CS2 onto a drill: pick the map (rotating), build the console command, start or steer CS2.

Split out of coach.practice (file size); practice imports `target` and `launch` as
`_target` / `_launch`, and tests patch `practice._launch`.
"""
from __future__ import annotations

import contextlib
import fcntl
import logging
import re
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path

from coach import clipyield, cs2ctl, dmqueue, menujoin, nadefocus, peekserver, plugindeployed, serverdrills
from coach.cs2ctl import NETCON_PORT
from coach.paths import ROOT
from coach import startstages

CONNECT_DELAY = 8.0  # s after the window, for a CS2 long up (coach.menujoin times a new one)
NO_WINDOW_S = 90.0  # CS2 has run this long but no window was found: join anyway
JOIN_WAIT_S = 20.0  # s for the plugin to see the player, else the join link again

log = logging.getLogger(__name__)

# CS2 game_type / game_mode pairs, for drills that load a map in a given mode.
GAME_MODES = {"casual": (0, 0), "competitive": (0, 1), "deathmatch": (1, 2)}


class PracticeError(Exception):
    """Start/finish refused; .code goes to the UI, .detail is extra data."""

    def __init__(self, code: str, detail: object = None) -> None:
        super().__init__(code)
        self.code, self.detail = code, detail


def name(drill: str) -> str:
    """The drill's name for kuhy ("Molotov and HE lineups", not "mollies"); its id if the plan has none."""
    if drill == "match":
        return "Premier match"
    from coach.gui_data import plan  # late: gui_data imports this module
    try:
        return next((d.get("name") or drill for d in plan()["drills"] if d.get("id") == drill), drill)
    except (OSError, ValueError, KeyError):
        return drill


def busy(drill: str) -> PracticeError:
    """Refused: `drill` (an id) runs already. Its detail is that drill's name, the one running, not
    the one asked for: the app said only "A drill is already running" (kuhy, 2026-12-19)."""
    return PracticeError("busy", name(drill))


@contextlib.contextmanager
def one_start(lock: Path, drill: str) -> Iterator[None]:
    """One drill start at a time, across processes (the app's next-drill advance, the lock
    window's start through the CLI). A second one restarted the drill server under the
    first, which gave up on it and loaded its fallback (kuhy: spray said loading, then came
    aim_botz). The second is refused as busy, named after the start in flight (the lock file
    holds its id); the lock window takes busy as started."""
    lock.parent.mkdir(exist_ok=True)
    with lock.open("a+") as f:  # not "w": that would wipe the id of the start in flight
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            f.seek(0)
            raise busy(f.read().strip() or drill) from None
        f.truncate(0)
        f.write(drill)
        f.flush()
        yield


def _sessions_of(drill: str) -> list[dict]:
    from coach.gui_data import load_tracker  # late: gui_data imports this module
    return [s for s in load_tracker()["sessions"] if s.get("drill") == drill]


RECENT_DECAY = 0.7  # a match weighs this much less than the next newer one
UNPLAYED_W = 0.1    # a map none of his matches is on


def map_weights() -> dict[str, float]:
    """map -> its matches' weight, the newest match 1, each older one RECENT_DECAY less. kuhy,
    2026-12-17: "drills seem to be hyperfocused on my last game ... test ALL SPOTS FROM ALL GAMES
    so far, with more weight given most recent games but lets not skip the other ones"."""
    from coach.setups import load_matches  # late: setups is heavy
    ms = load_matches()
    def played(i: int) -> tuple[int, int]:  # the match id in the demo name grows with time
        m = re.search(r"\d{15,}", str(ms[i].get("demo") or ""))
        return (int(m.group()) if m else 0, i)
    w: dict[str, float] = {}
    for rank, i in enumerate(sorted(range(len(ms)), key=played, reverse=True)):
        if mp := ms[i].get("map"):
            w[mp] = w.get(mp, 0) + RECENT_DECAY ** rank
    return w


def _pick(options: list, drill: str, key: str, focus: str | None = None) -> object:
    """Rotate: maps by his matches, each map's share of this drill's sessions its weight
    (map_weights; ties: the heavier, then list order); workshop maps, the least used. A drill with a
    `focus` map stays on it, then on the next, until it is mastered (coach.nadefocus)."""
    if key == "map" and focus and (mp := nadefocus.now(drill, focus, options)):
        return mp
    used = [s.get(key) for s in _sessions_of(drill)]
    if key == "map" and (w := map_weights()):
        def share(o: str) -> tuple[float, float, int]:
            ow = w.get(o, UNPLAYED_W)
            return used.count(o) / ow, -ow, options.index(o)
        return min(options, key=share)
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


def target(drill: dict, server: bool = True, avoid: list[str] | tuple[str, ...] = ()) -> dict:
    """What to load and how to recognise it in GSI: {cmd, map, id, mode, exec, label}.
    A drill with launch.server (coach.serverdrills: replayed peeks, ...) uses the local
    dedicated server when it can (`server`), on a map not in `avoid` (cleared today); then
    t["server"] is the drill id. Otherwise its console version (e.g. coach.setups' cfgs) is the fallback."""
    L = drill.get("launch") or {}
    t = {"exec": L.get("exec"), "mode": L.get("mode"), "modes": L.get("modes"), "map": None, "id": None, "cmd": None}
    if L.get("maps") and server and L.get("server") and (sd := serverdrills.get(drill["id"])) \
            and (rmaps := [m for m in sd.maps(L["maps"]) if m not in avoid]) and peekserver.usable(sd.id) \
            and plugindeployed.ok(sd.id):  # deployed from these sources (idea 1797770943-1)
        # A server drill: the local dedicated server runs the map, the client connects to it.
        # It comes first: the workshop map or console cfg below is its fallback.
        m = _pick(rmaps, drill["id"], "map", L.get("focus"))
        cmd = peekserver.connect_cmd()
        if sd.client_cfg:
            cfg_ready(sd.client_cfg)  # the plugin's key binds (peeks: F6/F7)
            cmd = f"exec {sd.client_cfg}; {cmd}"
        return t | {"map": m, "server": sd.id, "exec": None, "mode": None, "cmd": cmd}
    if L.get("workshop"):
        have = [w for w in L["workshop"] if cs2ctl.workshop_state(w["id"])["map"]]  # on disk: plays now
        w = _pick(have or L["workshop"], drill["id"], "workshop")
        ws = cs2ctl.workshop_state(w["id"])
        name = ws["map"] or w.get("map")
        if not ws["subscribed"] and not ws["map"]:
            cs2ctl.open_workshop_page(w["id"])
            raise PracticeError("subscribe", w["id"])
        if not name:
            raise PracticeError("downloading", w["id"])
        t |= {"map": name, "id": w["id"], "cmd": f"map_workshop {w['id']} {name}"}
        from coach import rmspawn  # Recoil Master: he spawns with the ladder's rifle (idea 1797775445-2)
        rmspawn.arm(drill, name)
    elif L.get("maps"):
        maps = L["maps"]
        if "{map}" in (t["exec"] or ""):  # per-map cfg, e.g. "cs2coach_peeks_{map}": maps that have one
            maps = [m for m in maps if cfg_ready(t["exec"].replace("{map}", m))]
            if not maps:
                raise PracticeError("nocfg", t["exec"])
        m = _pick(maps, drill["id"], "map", L.get("focus"))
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


def _connect_when_up(url: str, drill: str | None = None, timeout: float = 240.0) -> None:
    """Join via Steam, when coach.menujoin says. Shown or not: i3 opens CS2 on its own workspace,
    and the join must not wait for kuhy to look. A CS2 that runs but whose window is never found
    still gets the join after NO_WINDOW_S."""
    end, seen, window = time.time() + timeout, None, None
    menu = menujoin.Menu()
    while time.time() < end:
        if window is None and cs2ctl.cs2_window(visible=False):
            window = time.time()
        if lost := window is None and seen is not None and time.time() - seen >= NO_WINDOW_S:
            time.sleep(CONNECT_DELAY)
        if lost or menu.first_link(window, CONNECT_DELAY):
            _join(url, drill, menu)
            return
        if seen is None and cs2ctl.cs2_running():
            seen = time.time()
        time.sleep(menujoin.POLL_S)
    log.warning("CS2 did not come up in %.0f s: no join", timeout)


def _join(url: str, drill: str | None, menu: menujoin.Menu | None = None) -> None:
    """The join link; again while the plugin has not seen the player (a link sent while CS2
    is still loading is dropped), sooner while CS2 is at its menu."""
    sid = serverdrills.ready_session(drill) if drill else None
    menu = menu or menujoin.Menu()
    for i in range(menujoin.LINKS):
        if sid and serverdrills.joined(drill, sid):  # in already (the first link of a running CS2)
            return
        if not cs2ctl.cs2_running():  # he closed it: a link would open it again (kuhy, 2026-12-30)
            log.warning("CS2 was closed: no more joins")
            return
        _steam_url(url)
        startstages.link(drill)
        log.warning("join %d sent: %s", i + 1, url.rsplit("/", 1)[0])  # no password in the log
        if not sid or not menu.wait(lambda: serverdrills.joined(drill, sid), JOIN_WAIT_S):
            return


def launch_server(t: dict) -> str:
    """A server drill: join the local server. CS2 ignores `+connect` at launch and a key press
    in the main menu, so Steam's connect URL does it (live-tested): at once if CS2 runs,
    else after starting CS2 with the plugin's key cfg."""
    url = peekserver.connect_url()
    if cs2ctl.cs2_running():
        _steam_url(url)  # at once; a link CS2 drops (still leaving the last server) comes again
        startstages.link(t["server"])
        _join_later(url, t["server"])
        return "steam"
    ask_steam(t["server"])
    _join_later(url, t["server"])
    return "launched"


def ask_steam(drill: str) -> None:
    """Ask Steam for a server drill's cold CS2, with the plugin's key cfg (also coach.rejoin's
    second ask, when no CS2 process came of the first)."""
    cfg = serverdrills.DRILLS[drill].client_cfg
    _applaunch(["-netconport", str(NETCON_PORT), *(["+exec", cfg] if cfg else [])])


def _join_later(url: str, drill: str) -> None:
    """Wait for CS2 and join, outliving the caller: the lock starts drills through the
    short-lived `coach.practice --start` CLI, whose daemon thread died with it before CS2
    was up (CS2 stayed in the menu, the lock came back: "map not reached"), and a GUI
    restart killed it the same way. Its own scope, logs in the journal (cs2coach-join),
    the link rebuilt there so the password stays off the command line."""
    if not shutil.which("systemd-run") or not shutil.which("systemd-cat"):
        threading.Thread(target=_connect_when_up, args=(url, drill), daemon=True).start()
        return
    cmd = [*cs2ctl.OWN_SCOPE, "systemd-cat", "-t", "cs2coach-join",
           sys.executable, "-m", "coach.launch", "--join", drill]
    subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def launch(t: dict) -> str:
    """Get CS2 onto the target. Returns how: 'launched', 'netcon', 'hotkey' or 'steam'.
    Valve's Deathmatch (a mode, no map): the coach queues it in CS2's menu (coach.dmqueue)."""
    if t.get("server"):
        return launch_server(t)
    how = _client(t)
    if t.get("mode") == "deathmatch" and not t.get("cmd") and not dmqueue.in_dm():  # in one already: stay
        dmqueue.start(time.time(), disconnect=how != "launched")  # CS2 was up: leave any map first
    return how


def _client(t: dict) -> str:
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
    args = ["-netconport", str(NETCON_PORT)]
    if t.get("exec") and cmds:
        cmds.append(f"exec {t['exec']}")  # fallback; netcon runs it again once the map is up
    for c in cmds:
        args += ["+" + c.split()[0], *c.split()[1:]]
    _applaunch(args)
    return "launched"


def _applaunch(args: list[str]) -> None:
    """`steam -applaunch 730 args`, the clip recorder's CS2 out of Steam's way first: Steam counts
    it as CS2 running and refused his ("Game already running ()", kuhy 2026-12-19; coach.clipyield)."""
    clipyield.clear()
    subprocess.Popen(cs2ctl.steam(["-applaunch", "730", *args]), stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def main(argv: list[str]) -> None:
    """`python -m coach.launch --join DRILL`: the detached join of `_join_later`."""
    if argv[:1] != ["--join"] or len(argv) != 2:
        raise SystemExit("usage: python -m coach.launch --join DRILL")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    startstages.watch(argv[1])
    _connect_when_up(peekserver.connect_url(), argv[1])


if __name__ == "__main__":
    main(sys.argv[1:])
