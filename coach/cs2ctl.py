"""CS2 side of drill sessions: GSI cfg + token, netcon console, Workshop lookup.

Game State Integration (GSI): CS2 reads cfg/gamestate_integration_*.cfg at start
and POSTs game state (map, mode, kills) as JSON to the given URI, with the token
from the cfg in the body. netcon: `-netconport PORT` opens a plain-text console
on TCP; one command per line. On Linux CS2 never opens it (it needs `-tools`,
Windows only), so the drill cfg runs through the session hook instead.

Session hook: a local (listen) server runs `listenserver.cfg` on every map load
(the `lservercfgfile` cvar; CS2 ships no such file, so updates leave it alone).
Ours only runs `cs2coach_session.cfg`, which the coach fills with the running
drill's `exec` at start and empties when the session ends. So the drill map
comes up with the drill's bots, ammo and logging already set.
"""
from __future__ import annotations

import os
import re
import secrets
import shutil
import socket
import struct
import subprocess
import time
from pathlib import Path

from coach import cs2procs
from coach.paths import ROOT, cs2_dir, library_folders

DATA = ROOT / "data"
GSI_TOKEN = DATA / "gsi_token"
GSI_CFG = "gamestate_integration_cs2coach.cfg"
NETCON_PORT = 29210
GUI_PORT = 8765

HOOK_CFG = "listenserver.cfg"
SESSION_CFG = "cs2coach_session.cfg"
HOOK_TEXT = ("// cs2-coach: run the current drill's cfg on every local map load\nexec cs2coach_session\n"
             "// a server log of every local game: csgo/logs/<time>.log tells an offline game (bots) from\n"
             "// Valve's servers, where this never runs (coach.dmdrill.local_games)\n"
             'sv_logfile "1"\nlog on\n'
             "// the key the coach presses to load the next drill's map (see switch_map)\n"
             'bind "SCROLLLOCK" "exec cs2coach_next"\n')


def cfg_dir() -> Path | None:
    """CS2's cfg folder, or None if CS2 is not installed."""
    cs2 = cs2_dir()
    return cs2 / "game" / "csgo" / "cfg" if cs2 else None


NEXT_CFG = "cs2coach_next.cfg"
NEXT_KEY = "Scroll_Lock"  # X keysym; autoexec binds SCROLLLOCK to `exec cs2coach_next`


def switch_map(cmd: str) -> bool:
    """Load `cmd` in a running CS2 without a console: write it to cs2coach_next.cfg,
    bring CS2 to the front and press the key bound to it (autoexec and the map-load
    hook both bind it). False if it could not even be tried."""
    d = cfg_dir()
    if d is None or not d.is_dir():
        return False
    (d / NEXT_CFG).write_text(f"// written by cs2-coach: the next drill's map\n{cmd}\n")
    win = cs2_window()
    if win is None:
        return False
    # The key must reach CS2, not the coach window the player just clicked: bring CS2 forward.
    done = subprocess.run(["xdotool", "windowactivate", "--sync", win, "key", "--clearmodifiers", NEXT_KEY],
                          check=False, capture_output=True, timeout=10)
    return done.returncode == 0


def cs2_window(visible: bool = True) -> str | None:
    """X window id of CS2's game window (exact class "cs2", not "cs2-coach"), or None.
    `visible=False` also finds it on a workspace not shown (i3 puts CS2 on its own)."""
    for args in (["--pid", _cs2_pid()] if _cs2_pid() else [], ["--classname", "^cs2$"]):
        if not args:
            continue
        try:
            out = subprocess.run(["xdotool", "search", *(["--onlyvisible"] if visible else []), *args],
                                 check=False, capture_output=True, text=True, timeout=5).stdout.split()
        except (OSError, subprocess.TimeoutExpired):
            return None
        if out:
            return out[-1]
    return None


def _cs2_pid() -> str | None:
    out = cs2procs.his()  # his game, never the POV clip recorder's headless one
    return out[0] if out else None


def quit_cs2(wait_s: float = 20.0) -> bool:
    """Close CS2 (SIGTERM, then SIGKILL); True once it is gone."""
    subprocess.run(["pkill", "-TERM", "-x", "cs2"], check=False)
    end = time.time() + wait_s
    while time.time() < end:
        if not cs2_running():
            return True
        time.sleep(0.5)
    subprocess.run(["pkill", "-KILL", "-x", "cs2"], check=False)
    time.sleep(1)
    return not cs2_running()


def set_session_cfg(exec_name: str | None) -> Path | None:
    """Make the next local map load run `exec_name` (None: nothing). Also (re)writes the hook."""
    d = cfg_dir()
    if d is None or not d.is_dir():
        return None
    hook = d / HOOK_CFG
    if not hook.exists() or hook.read_text() != HOOK_TEXT:
        hook.write_text(HOOK_TEXT)
    body = f"exec {exec_name}\n" if exec_name else "// no cs2-coach session running\n"
    (d / SESSION_CFG).write_text("// written by cs2-coach for the running drill\n" + body)
    repo, dest = ROOT / "cfg" / f"{exec_name}.cfg", d / f"{exec_name}.cfg"
    if repo.is_file() and (not dest.exists() or dest.read_bytes() != repo.read_bytes()):
        shutil.copyfile(repo, dest)  # a new repo cfg, before run.sh deployed it
    return d / SESSION_CFG


# ---- GSI ----------------------------------------------------------------------

def gsi_token() -> str:
    DATA.mkdir(exist_ok=True)
    if not GSI_TOKEN.exists():
        GSI_TOKEN.write_text(secrets.token_urlsafe(24))
        GSI_TOKEN.chmod(0o600)
    return GSI_TOKEN.read_text().strip()


def gsi_cfg_text() -> str:
    return f'''"cs2-coach"
{{
 "uri"       "http://127.0.0.1:{GUI_PORT}/api/gsi"
 "timeout"   "5.0"
 "buffer"    "0.1"
 "throttle"  "0.1"
 "heartbeat" "10.0"
 "auth" {{ "token" "{gsi_token()}" }}
 "data"
 {{
  "provider" "1"
  "map" "1"
  "round" "1"
  "player_id" "1"
  "player_state" "1"
  "player_match_stats" "1"
  "player_weapons" "1"
  "player_position" "1"
 }}
}}
'''


def install_gsi() -> Path | None:
    """Write the GSI cfg into CS2's cfg folder (CS2 reads it at start). None if CS2 is missing."""
    cs2 = cs2_dir()
    if not cs2:
        return None
    dest = cs2 / "game" / "csgo" / "cfg" / GSI_CFG
    text = gsi_cfg_text()
    if not dest.exists() or dest.read_text() != text:
        dest.write_text(text)
    return dest


def gsi_auth_ok(body: dict) -> bool:
    got = str((body.get("auth") or {}).get("token", ""))
    return secrets.compare_digest(got, gsi_token())


# ---- CS2 control ----------------------------------------------------------------

def cs2_running() -> bool:
    """His CS2 runs (coach.cs2procs: not the clip recorder's own)."""
    return bool(cs2procs.his())


def demo_open() -> bool:
    """A CS2 process has a .dem file open (a demo playing back, as far as /proc shows): its
    GSI posts look like a match of his (mode competitive, his own view)."""
    for pid in cs2procs.his():  # the clip recorder plays demos all the time
        try:
            fds = list(Path(f"/proc/{pid}/fd").iterdir())
        except OSError:
            continue
        for fd in fds:
            try:
                if os.readlink(fd).endswith(".dem"):
                    return True
            except OSError:
                continue
    return False


def netcon(cmds: list[str]) -> bool:
    """Send console commands over CS2's netcon port. False if CS2 has no netcon open."""
    try:
        with socket.create_connection(("127.0.0.1", NETCON_PORT), timeout=1.5) as s:
            for c in cmds:
                s.sendall((c + "\n").encode())
                time.sleep(0.15)
        return True
    except OSError:
        return False


def netcon_bind() -> str | None:
    """Local address CS2's netcon listens on (from /proc/net/tcp), or None."""
    want = f":{NETCON_PORT:04X}"
    for table in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            lines = Path(table).read_text().splitlines()[1:]
        except OSError:
            continue
        for ln in lines:
            local, st = ln.split()[1], ln.split()[3]
            if st == "0A" and local.endswith(want):  # 0A = LISTEN
                addr = local.split(":")[0]
                return {"0100007F": "127.0.0.1", "00000000": "0.0.0.0"}.get(addr, addr)
    return None


def workshop_dirs() -> list[Path]:
    return [lib / "steamapps" / "workshop" for lib in library_folders()]


def _vpk_tree(path: Path) -> list[tuple[str, str, str]]:
    """(extension, folder, name) of every file listed in a VPK directory (v1 or v2)."""
    b = path.read_bytes()
    if len(b) < 12 or struct.unpack_from("<I", b)[0] != 0x55AA1234:
        return []
    i = 12 if struct.unpack_from("<I", b, 4)[0] == 1 else 28
    out: list[tuple[str, str, str]] = []

    def text() -> str:
        nonlocal i
        j = b.index(b"\0", i)
        r, i = b[i:j].decode(errors="replace"), j + 1
        return r

    while ext := text():
        while folder := text():
            while name := text():
                preload = struct.unpack_from("<H", b, i + 4)[0]
                i += 18 + preload  # crc, preload size, archive, offset, length, terminator
                out.append((ext, folder, name))
    return out


OFFICIAL_PREFIXES = ("de", "cs", "ar")


def vpk_map_name(d: Path, wid: int) -> str | None:
    """The map in a downloaded Workshop item.

    Small items are one `<map>.vpk`. Big ones are split (`<id>_dir.vpk`, `<id>_000.vpk`, ...)
    and hold the map as a nested `maps/<map>.vpk` (plus `maps/<map>_3dsky.vpk` for the sky).
    """
    vpks = sorted(d.glob("*.vpk")) if d.is_dir() else []
    split = [p for p in vpks if p.stem.startswith(f"{wid}_")]
    if not split:
        return vpks[0].stem.removesuffix("_dir") if vpks else None
    head = d / f"{wid}_dir.vpk"
    try:
        tree = _vpk_tree(head) if head.exists() else []
    except (OSError, ValueError, struct.error):
        tree = []
    maps = [n for e, f, n in tree if e == "vpk" and f.strip("/") == "maps" and not n.endswith("_3dsky")]
    # An add-on to an official map (Yprac prefire): cfg/maps/de_mirage.cfg loads its own
    # parts (spawn_group_load prefire_mirage) on top of Valve's map, so that map is the one
    # to load; prefire_mirage alone has no world and the player falls into the void.
    base = [n for e, f, n in tree if e == "cfg" and f.strip("/") == "cfg/maps"
            and n.split("_")[0] in OFFICIAL_PREFIXES and n not in maps]
    return base[0] if base else maps[0] if maps else None


def workshop_state(wid: int) -> dict:
    """subscribed: in appworkshop_730.acf; map: map name from the downloaded .vpk, if any."""
    subscribed, name = False, None
    for w in workshop_dirs():
        acf = w / "appworkshop_730.acf"
        if acf.exists() and re.search(rf'"{wid}"\s*\{{', acf.read_text(errors="replace")):
            subscribed = True
        name = vpk_map_name(w / "content" / "730" / str(wid), wid) or name
    return {"id": wid, "subscribed": subscribed, "map": name}


# Steam (and the CS2 it starts) must not live in the caller's cgroup: started from the GUI
# service, a restart of that service (run.sh, an update) would kill the game with it.
OWN_SCOPE = ["systemd-run", "--user", "--scope", "--quiet", "--collect"]


def steam(args: list[str]) -> list[str]:
    """`steam args` in a scope of its own (plain `steam` if systemd-run is missing)."""
    import shutil
    return (OWN_SCOPE if shutil.which("systemd-run") else []) + ["steam", *args]


def open_workshop_page(wid: int) -> None:
    subprocess.Popen(steam([f"steam://url/CommunityFilePage/{wid}"]),
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
