"""CS2 side of drill sessions: GSI cfg + token, netcon console, Workshop lookup.

Game State Integration (GSI): CS2 reads cfg/gamestate_integration_*.cfg at start
and POSTs game state (map, mode, kills) as JSON to the given URI, with the token
from the cfg in the body. netcon: `-netconport PORT` opens a plain-text console
on TCP; one command per line.
"""
from __future__ import annotations

import re
import secrets
import socket
import subprocess
import time
from pathlib import Path

from coach.paths import ROOT, cs2_dir, library_folders

DATA = ROOT / "data"
GSI_TOKEN = DATA / "gsi_token"
GSI_CFG = "gamestate_integration_cs2coach.cfg"
NETCON_PORT = 29210
GUI_PORT = 8765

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
 "throttle"  "0.5"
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
    return subprocess.run(["pgrep", "-x", "cs2"], check=False, capture_output=True).returncode == 0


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


def workshop_state(wid: int) -> dict:
    """subscribed: in appworkshop_730.acf; map: map name from the downloaded .vpk, if any."""
    subscribed, name = False, None
    for w in workshop_dirs():
        acf = w / "appworkshop_730.acf"
        if acf.exists() and re.search(rf'"{wid}"\s*\{{', acf.read_text(errors="replace")):
            subscribed = True
        d = w / "content" / "730" / str(wid)
        vpks = sorted(d.glob("*.vpk")) if d.is_dir() else []
        if vpks:
            name = vpks[0].stem.removesuffix("_dir")
    return {"id": wid, "subscribed": subscribed, "map": name}


def open_workshop_page(wid: int) -> None:
    subprocess.Popen(["steam", f"steam://url/CommunityFilePage/{wid}"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
