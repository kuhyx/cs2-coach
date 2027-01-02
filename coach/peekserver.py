"""The local CS2 dedicated server for the server drills (tools/peekserver/, coach.serverdrills).

One server for every drill: each drill is a plugin on it, and boot(drill, ...) writes
that drill's session file before the server starts on the map.

It lives in its own folder (coach.serverdrills.server_home(); never the Steam
client's CS2) and runs as a transient systemd user unit, so it has a cgroup of
its own (a GUI restart does not kill it) and stops with `systemctl --user stop`.
It runs under another name (cs2-peeksrv, a symlink to the server's cs2), so
`pgrep -x cs2` keeps meaning the game client only.

`+ip 127.0.0.1`, `+sv_lan 1`. CS2 still opens its game socket (UDP) on every
interface, and LAN, Tailscale and WireGuard all count as "LAN", so the server also
has a password only the coach knows (data/peekserver.secret). `-insecure` is the
server's own flag; the client starts as always (VAC on) and joins with
`password ...; connect 127.0.0.1:PORT`.
"""
from __future__ import annotations

import json
import re
import secrets
import shutil
import subprocess
import time
from pathlib import Path

from coach import serverdrills
from coach.paths import ROOT, cs2_dir

PORT = 27115
TV_PORT = 27020  # GOTV (the game's default); the bot e2e's own server takes others (coach.testserver)
UNIT = "cs2-coach-peekserver.service"
UPDATE_UNIT = "cs2-coach-peekserver-update.service"
DEMO_STOP_S = 3.0  # the plugin ends its demo within this (end_demo)
DEMO_DONE_S = 5.0  # then the engine writes it out within this (demo_done; about 1 s)
SRV_NAME = "cs2-peeksrv"
MARK = ROOT / "data" / "peekserver.json"
SECRET = ROOT / "data" / "peekserver.secret"
INSTALL = ROOT / "tools" / "peekserver" / "install.sh"
READY_S = 120.0


def console_log() -> Path:
    """The server console, line by line (-condebug; the journal only gets it in blocks).
    It lands in Metamod's folder: gameinfo.gi makes that the default write path."""
    return server_root() / "game" / "csgo" / "addons" / "metamod" / "console.log"


def server_root() -> Path:
    return serverdrills.server_root()


def binary() -> Path:
    return server_root() / "game" / "bin" / "linuxsteamrt64" / SRV_NAME


def plugin(drill: str) -> Path:
    name = serverdrills.DRILLS[drill].plugin
    return server_root() / "game" / "csgo" / "addons" / "counterstrikesharp" / "plugins" / name / f"{name}.dll"


def password() -> str:
    """The server password, made once (random) and kept in data/ (readable by kuhy only)."""
    try:
        pw = SECRET.read_text().strip()
    except OSError:
        pw = ""
    if not pw:
        pw = secrets.token_hex(8)
        SECRET.parent.mkdir(exist_ok=True)
        SECRET.touch(mode=0o600)
        SECRET.write_text(pw)
    return pw


def connect_cmd() -> str:
    return f"password {password()}; connect 127.0.0.1:{PORT}"


def connect_url() -> str:
    """Steam's join link: works on a running CS2 (a `+connect` launch option does not)."""
    return f"steam://connect/127.0.0.1:{PORT}/{password()}"


def args(mp: str, port: int | None = None) -> list[str]:
    """The server's command line: dedicated, insecure, LAN only, loopback only. GOTV on, no
    delay, for the session's demo (the plugin starts it: coach.recording); it takes a slot.
    Awake while empty: a hibernating server runs no plugin timers (the ready file never comes)."""
    return [str(binary()), "-dedicated", "-insecure", "-condebug", "+ip", "127.0.0.1", "-port", str(port or PORT),
            "-maxplayers", "5", "+sv_lan", "1", "+sv_password", password(), "+game_type", "0", "+game_mode", "1",
            "+tv_enable", "1", "+tv_port", str(TV_PORT), "+tv_delay", "0", "+tv_autorecord", "0", "+tv_advertise_watchable", "0",
            "+sv_hibernate_when_empty", "0", "+map", mp]


IDLE = ["--property=Nice=19", "--property=CPUWeight=1", "--property=IOWeight=1"]
# before everything else: starved, it dropped him mid-rep, "overflow" (kuhy, 2027-01-02: load 85 on 12 cores)
LIVE = ["--property=CPUWeight=10000"]


def unit_command(mp: str, idle: bool = False) -> list[str]:
    """systemd-run line: a transient service of its own, collected when it stops. Started
    from game/ with LD_LIBRARY_PATH as cs2.sh does: from anywhere else Metamod cannot find
    the game's server library and the server crashes at once. `idle`: CPU only when nothing
    else wants it (a test server next to his running CS2). CPUWeight does it: the engine resets
    its own nice level (one thread at -15), and IOWeight needs an io controller (none here)."""
    game = server_root() / "game"  # like Valve's game/cs2.sh: run from game/, libraries from bin/
    return ["systemd-run", "--user", f"--unit={UNIT}", "--collect", "--quiet",
            f"--working-directory={game}", f"--setenv=LD_LIBRARY_PATH={binary().parent}",
            "--property=LimitNOFILE=65535", "--property=KillMode=mixed",
            "--property=TimeoutStopSec=15", *(IDLE if idle else LIVE), *args(mp)]


def buildid(acf: Path) -> str | None:
    try:
        m = re.search(r'"buildid"\s+"(\d+)"', acf.read_text(errors="replace"))
    except OSError:
        return None
    return m.group(1) if m else None


def current() -> bool:
    """The server has the client's CS2 build (an older server refuses the newer client).
    Unknown either side: assume yes, the connect will tell."""
    cs2 = cs2_dir()
    client = buildid(cs2.parent.parent / "appmanifest_730.acf") if cs2 else None
    server = buildid(server_root() / "steamapps" / "appmanifest_730.acf")
    return client is None or server is None or client == server


def installed(drill: str) -> bool:
    return binary().exists() and plugin(drill).exists()


def usable(drill: str) -> bool:
    """Installed (with the drill's plugin) and current; otherwise start an update in the
    background (it builds every plugin) and say no."""
    if installed(drill) and current():
        return True
    update_async()
    return False


def _active(unit: str) -> bool:
    return subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit], check=False).returncode == 0


def update_async() -> None:
    """Run tools/peekserver/install.sh in its own unit (steamcmd update, plugin rebuild)."""
    if not shutil.which("systemd-run") or _active(UPDATE_UNIT) or running():
        return
    subprocess.run(["systemd-run", "--user", f"--unit={UPDATE_UNIT}", "--collect", "--quiet", str(INSTALL)],
                   check=False, capture_output=True)


def running() -> bool:
    return subprocess.run(["pgrep", "-x", SRV_NAME], check=False, capture_output=True).returncode == 0


def start(drill: str, mp: str) -> bool:
    """Start the server on `mp` for `drill` (stops an old one first). False if systemd-run refused."""
    stop(force=True)
    subprocess.run(["systemctl", "--user", "reset-failed", UNIT], check=False, capture_output=True)
    done = subprocess.run(unit_command(mp), check=False, capture_output=True)
    if done.returncode != 0:
        return False
    MARK.parent.mkdir(exist_ok=True)
    MARK.write_text(json.dumps({"drill": drill, "map": mp, "started": time.time()}))
    from coach import drillchat  # Claude answers his chat while the server runs (kuhy, 2026-12-18)
    drillchat.start_unit()
    return True


def wait_ready(drill: str, sid: str, timeout: float = READY_S, poll: float = 1.0) -> bool:
    """Wait until the drill's plugin reports the map up with session `sid`."""
    end = time.time() + timeout
    while time.time() < end:
        if serverdrills.ready(drill, sid):
            return True
        if not _active(UNIT):
            return False
        time.sleep(poll)
    return False


def boot(drill: str, mp: str, minutes: float, **opts: object) -> str | None:
    """Session file for the drill's plugin (`opts`: its session's, e.g. start_spot), server up
    on `mp`: the session id, or None if the server did not report the map within READY_S
    (then it is stopped again)."""
    sid = f"{int(time.time())}-{mp}"
    serverdrills.write_session(drill, mp, sid, minutes, **opts)
    if start(drill, mp) and wait_ready(drill, sid):
        return sid
    stop(force=True)
    return None


def stop(force: bool = False) -> None:
    """Stop the server if the coach started it (or `force`). Its demo ended (end_demo), it is
    killed (SIGKILL) once the engine has written it out (demo_done): nothing is left to save, and
    the engine's own shutdown on SIGTERM crashed in CounterStrikeSharp's runtime (213 of 216 core
    dumps since 2026-12-14, a stack smash in libcoreclr seconds after "demo stopped"; kuhy,
    2026-12-18: "yes, fix it please"). No answer from the plugin, or the demo not written out:
    SIGTERM as before, so the engine still closes the demo."""
    if not force and not MARK.exists():
        return
    if end_demo() and demo_done():
        subprocess.run(["systemctl", "--user", "kill", "--signal=SIGKILL", UNIT], check=False, capture_output=True)
    subprocess.run(["systemctl", "--user", "stop", UNIT], check=False, capture_output=True)
    MARK.unlink(missing_ok=True)


def ended(drill: str) -> bool:
    """The plugin wrote its session's end row ("complete", "timeup"), which ended the GOTV demo."""
    sid = serverdrills._ready(drill, name="session.json").get("id")
    return bool(sid) and any(r.get("event") in ("complete", "timeup") for r in serverdrills.rows(drill, str(sid)))


def end_demo(wait: float = DEMO_STOP_S, poll: float = 0.25) -> bool:
    """Before the server stops: the drill's plugin ends its GOTV demo (it polls for stop.json,
    runs tv_stoprecord and removes the file), else the demo is cut off unfinished."""
    try:
        drill = json.loads(MARK.read_text())["drill"]
        flag = serverdrills.folder(drill) / "stop.json"
    except (OSError, ValueError, KeyError, TypeError):
        return False
    if not running():
        return False
    if ended(drill):
        return True  # it ended the demo with its end row (Drill.Row): after it, it may not answer (19 s)
    flag.write_text("{}")
    end = time.time() + wait
    while flag.exists() and time.time() < end:
        time.sleep(poll)
    done = not flag.exists()
    flag.unlink(missing_ok=True)
    return done


def demo_done(wait: float = DEMO_DONE_S, poll: float = 0.25) -> bool:
    """The engine wrote the stopped demo out: tv_stoprecord only asks, the frames go out in the
    background (HLTVServerAsync) and the console says "Completed SourceTV demo" about 1 s later.
    Killed before that, the file kept its header and not one frame (bot e2e 2026-12-18: "demo
    stopped" and the kill in the same second, so "one round, its clock at 60 min" found no game
    rules in it). True with no demo started at all."""
    end = time.time() + wait
    while True:
        try:
            log = console_log().read_text(errors="replace")
        except OSError:
            return False
        started = log.rfind("Recording SourceTV replay")
        if started < 0 or log.rfind("Completed SourceTV demo") > started:
            return True
        if time.time() >= end:
            return False
        time.sleep(poll)
