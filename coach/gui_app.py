"""The Flutter app's side of the GUI server (kuhy, 2026-12-16: the coach on his phone too).

The app talks to coach.gui from the phone over the LAN or the WireGuard tunnel, and on the
desktop over 127.0.0.1. Each request carries the app token (header X-CS2C-App,
data/app_token, made once and kept; the phone build gets it at install). Without it a
non-loopback address answers 403 to everything.

Routes (GET) on top of the web GUI's:
    /api/app/state           the state, matches without their heavy map data
    /api/match/<id>          one match report, whole
    /api/replay/<id>         its 2D replay (coach.replay), gzip
    /api/radar               map transforms (coach.radar); /api/radar/<name>.png the image
    /api/video/<review id>   the session's screen video, with Range for seeking
    /api/phonevideo/<review id>  its phone-sized copy (coach.phonevideo, 409 "preparing" until made)
    /api/phoneclip/<match>/<tick>  a round clip's phone-sized copy, the same way
    /api/change/<sha>        the whole message of a change he can rate (coach.changes)
    /api/gamefacts           the guns' damage and prices and the money rules (coach.gamefacts)
    /api/lineups             the nade book on the radar, for the phone (coach.phonelineups)
    /api/callouts[/<map>]    the callouts trainer's maps, or one map's names (coach.calloutquiz)
"""
from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
from pathlib import Path

from coach import calloutquiz, changes, gamefacts, gui_data, phonelineups, phonevideo, radar, replay, roundclips, sessionreview
from coach.paths import MATCHES, ROOT

APP_TOKEN = ROOT / "data" / "app_token"
APP_HOSTS = ROOT / "data" / "app_hosts"
HEADER = "X-CS2C-App"
ID = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
HEAVY = ("paths", "lost_duels", "throws")
CHUNK = 256 * 1024
VIDEO_TYPES = {".mkv": "video/x-matroska", ".mp4": "video/mp4", ".webm": "video/webm"}


def app_token() -> str:
    """The app's token, made on first use (0600)."""
    try:
        t = APP_TOKEN.read_text().strip()
    except OSError:
        t = ""
    if not t:
        t = secrets.token_urlsafe(32)
        APP_TOKEN.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(APP_TOKEN, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(t + "\n")
    return t


def token_ok(sent: str | None) -> bool:
    return bool(sent) and secrets.compare_digest(sent or "", app_token())


def app_hosts() -> list[str]:
    """Addresses the app reaches the PC on: data/app_hosts (one per line) if present, else
    the WireGuard address (wg0) and the LAN address of the default route."""
    try:
        listed = [ln.strip() for ln in APP_HOSTS.read_text().splitlines() if ln.strip() and ln[0] != "#"]
        return listed
    except OSError:
        pass
    out: list[str] = []
    try:
        route = subprocess.run(["ip", "-4", "route", "show", "default"], capture_output=True, text=True,
                               timeout=3, check=False).stdout.split()
        lan = route[route.index("dev") + 1] if "dev" in route else ""
        for dev in ("wg0", lan):
            if not dev:
                continue
            a = subprocess.run(["ip", "-4", "-o", "addr", "show", "dev", dev], capture_output=True, text=True,
                               timeout=3, check=False).stdout
            out += [m for m in re.findall(r"inet (\d+\.\d+\.\d+\.\d+)/", a) if m not in out]
    except (OSError, subprocess.TimeoutExpired):
        return out
    return out


def slim(state: dict) -> dict:
    """The state without the matches' map data (the map view asks /api/match/<id>)."""
    out = dict(state)
    out["matches"] = [{k: v for k, v in m.items() if k not in HEAVY} | {"_heavy": [k for k in HEAVY if k in m]}
                      for m in state.get("matches") or []]
    return out


def match(i: str) -> dict | None:
    if not ID.match(i):
        return None
    try:
        return json.loads((MATCHES / f"{i}.json").read_text()) | {"_id": i}
    except (OSError, ValueError):
        return None


def video(review_id: str) -> Path | None:
    """The session video of a review, if it is still on disk."""
    if not ID.match(review_id):
        return None
    try:
        r = json.loads((sessionreview.REVIEWS / f"{review_id}.json").read_text())
    except (OSError, ValueError):
        return None
    f = Path(str(r.get("video") or ""))
    return f if r.get("video") and f.is_file() and f.suffix in VIDEO_TYPES else None


def route(path: str) -> tuple[int, bytes, str, dict] | Path | None:
    """(code, body, type, headers) for an app route, a Path to stream, or None (not ours)."""
    js = "application/json"
    if path == "/api/app/state":
        return 200, json.dumps(slim(gui_data.state()), default=str).encode(), js, {}
    if path == "/api/radar":
        return 200, json.dumps(radar.overviews()).encode(), js, {}
    if path == "/api/gamefacts":
        return 200, json.dumps(gamefacts.load()).encode(), js, {}
    if path == "/api/lineups":
        return 200, json.dumps(phonelineups.load()).encode(), js, {}
    if path.startswith("/api/callouts"):
        return calloutquiz.route(path)
    parts = path.split("/")
    if len(parts) == 5 and parts[1:3] == ["api", "clip"]:  # /api/clip/<match>/<tick>: the POV mkv
        f = roundclips.clip_file(parts[3], parts[4])
        return f if f else (404, b'{"error":"clip"}', js, {})
    if len(parts) == 5 and parts[1:3] == ["api", "phoneclip"]:  # its phone-sized copy
        f = roundclips.clip_file(parts[3], parts[4])
        return phonevideo.serve(f, phonevideo.clip_out(parts[3], parts[4])) if f else (404, b'{"error":"clip"}', js, {})
    if len(parts) != 4 or parts[1] != "api":
        return None
    kind, arg = parts[2], parts[3]
    if kind == "match":
        m = match(arg)
        return (200, json.dumps(m).encode(), js, {}) if m else (404, b'{"error":"match"}', js, {})
    if kind == "replay":
        body = replay.load(arg, match(arg))
        return (200, body, js, {"Content-Encoding": "gzip"}) if body else (404, b'{"error":"replay"}', js, {})
    if kind == "radar" and arg.endswith(".png"):
        f = radar.image(arg.removesuffix(".png"))
        return (200, f.read_bytes(), "image/png", {"Cache-Control": "max-age=86400"}) if f \
            else (404, b'{"error":"radar"}', js, {})
    if kind == "change":
        b = changes.body(arg)
        return (200, json.dumps({"body": b}).encode(), js, {}) if b is not None else (404, b'{"error":"change"}', js, {})
    if kind == "video":
        return video(arg) or (404, b'{"error":"video"}', js, {})
    if kind == "phonevideo":
        f = video(arg)
        return phonevideo.serve(f, phonevideo.video_out(arg)) if f else (404, b'{"error":"video"}', js, {})
    return None


def byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    """(first, last) of a `Range: bytes=a-b` header; None for the whole file or a bad header."""
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", (header or "").strip())
    if not m or not (m.group(1) or m.group(2)) or size == 0:
        return None
    if not m.group(1):
        return max(0, size - int(m.group(2))), size - 1
    a = int(m.group(1))
    b = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
    return (a, b) if a <= b else None


def send_file(h, f: Path) -> None:
    """Stream f to the request handler h, honouring one byte range."""
    size = f.stat().st_size
    rng = byte_range(h.headers.get("Range"), size)
    a, b = rng or (0, size - 1)
    h.send_response(206 if rng else 200)
    h.send_header("Content-Type", VIDEO_TYPES.get(f.suffix, "application/octet-stream"))
    h.send_header("Accept-Ranges", "bytes")
    h.send_header("Content-Length", str(b - a + 1))
    if rng:
        h.send_header("Content-Range", f"bytes {a}-{b}/{size}")
    h.end_headers()
    with f.open("rb") as src:
        src.seek(a)
        left = b - a + 1
        while left > 0:
            chunk = src.read(min(CHUNK, left))
            if not chunk:
                break
            try:
                h.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                return  # the player seeks by dropping the connection
            left -= len(chunk)
