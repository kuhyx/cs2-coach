"""Valve's match demos, fetched for kuhy: no Watch > Your Matches > Download (kuhy, 2026-12-15).

    uv run python -m coach.matchfetch login              once: a QR code, one tap in the Steam app
    uv run python -m coach.matchfetch login --password   or account + password (approve in the app)
    uv run python -m coach.matchfetch fetch [--force]    his recent matches' demos into demos/
    uv run python -m coach.matchfetch code CSGO-xxxxx-xxxxx-xxxxx-xxxxx-xxxxx
    uv run python -m coach.matchfetch status

kuhy approved (2026-12-15) that the coach logs into Steam and CS2's game coordinator as him.
Only the refresh token is kept (data/steam_refresh_token, mode 0600, gitignored, never printed);
never the password. The Steam side is tools/matchfetch/helper.mjs (steam-session, steam-user,
globaloffensive). It logs in as a second session (the desktop client stays logged in) and asks
the GC only while no game of his runs: Python checks `pgrep -x cs2`, the helper Steam's
playingState. So a match's end (GSI gameover) only marks a fetch as due; the GUI's upkeep starts
the ingest service once CS2 is closed, and ingest fetches first (also on its 30 min timer).
"""
from __future__ import annotations

import argparse
import base64
import bz2
import getpass
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

from coach.paths import DEMOS, MATCHES, ROOT

DATA = ROOT / "data"
TOKEN = DATA / "steam_refresh_token"
STATE = DATA / "matchfetch.json"
ACTIVE = DATA / "active.json"  # coach.practice's session file
HELPER = ROOT / "tools" / "matchfetch" / "helper.mjs"
IDLE = ["nice", "-n", "19", "ionice", "-c", "3"]
MIN_GAP = 20 * 60        # the ingest path unit fires often: the GC at most this often, unless due
KICK_GAP = 5 * 60        # upkeep starts the ingest service at most this often
FETCH_LIMIT = 120        # s, the helper's GC run (it gives up after 60 s itself)
LOGIN_LIMIT = 240        # s, a login (the helper's own timeout is 180 s)
MODES = {"competitive", "premier", "scrimcomp2v2"}  # GC matches with a demo
INGEST = "cs2-coach-ingest.service"
SHARE_DICT = "ABCDEFGHJKLMNOPQRSTUVWXYZabcdefhijkmnopqrstuvwxyz23456789"
LOCK = threading.Lock()
_LOGIN: dict = {"state": "idle"}


# ---- share codes

def decode_sharecode(code: str) -> dict:
    """CSGO-xxxxx-xxxxx-xxxxx-xxxxx-xxxxx -> matchId, outcomeId (the reservation), token. The 25
    chars are a base-57 number, last char first; as 18 big-endian bytes it holds three
    little-endian fields: matchId (8 bytes), outcomeId (8), token (2)."""
    m = re.search(r"CSGO((?:-[A-Za-z0-9]{5}){5})(?![A-Za-z0-9])", code)
    if not m:
        raise ValueError("not a share code (CSGO-xxxxx-xxxxx-xxxxx-xxxxx-xxxxx)")
    n = 0
    for c in reversed(m.group(1).replace("-", "")):
        i = SHARE_DICT.find(c)
        if i < 0:
            raise ValueError(f"not a share code character: {c}")
        n = n * len(SHARE_DICT) + i
    if n >= 1 << 144:
        raise ValueError("share code out of range")
    b = n.to_bytes(18, "big")
    le = lambda x: str(int.from_bytes(x, "little"))  # noqa: E731
    return {"matchId": le(b[:8]), "outcomeId": le(b[8:16]), "token": le(b[16:])}


# ---- token and state

def token() -> str | None:
    try:
        return TOKEN.read_text().strip() or None
    except OSError:
        return None


def save_token(t: str) -> None:
    """Only the refresh token, owner-only, replaced atomically; a new token is not expired."""
    DATA.mkdir(exist_ok=True)
    tmp = TOKEN.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(t)
    os.chmod(tmp, 0o600)
    os.replace(tmp, TOKEN)
    with LOCK:
        st = load_state()
        st.pop("expired", None)
        save_state(st)


def load_state() -> dict:
    try:
        st = json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}
    return st if isinstance(st, dict) else {}


def save_state(st: dict) -> None:
    DATA.mkdir(exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=1))
    tmp.replace(STATE)


def token_state() -> str:
    """ok, missing (never logged in) or expired (Steam refused it): then the GUI offers the login."""
    if not token():
        return "missing"
    return "expired" if load_state().get("expired") else "ok"


def cs2_running() -> bool:
    return subprocess.run(["pgrep", "-x", "cs2"], check=False, capture_output=True).returncode == 0


# ---- the Steam helper

def helper(cmd: str, req: dict, on_row: Callable[[dict, subprocess.Popen], None] | None = None,
           limit: float = FETCH_LIMIT) -> list[dict]:
    """Run helper.mjs `cmd` at idle priority with `req` on stdin; its JSON lines, each also
    passed to on_row (which may answer on the process's stdin). Killed after `limit` s."""
    try:
        p = subprocess.Popen([*IDLE, "node", str(HELPER), cmd], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             text=True, cwd=HELPER.parent)
    except OSError as e:
        return [{"error": f"node: {e}"}]
    timer = threading.Timer(limit, p.kill)
    timer.start()
    rows: list[dict] = []
    try:
        p.stdin.write(json.dumps(req) + "\n")  # type: ignore[union-attr]
        p.stdin.flush()  # type: ignore[union-attr]
        for line in p.stdout:  # type: ignore[union-attr]
            try:
                row = json.loads(line)
            except ValueError:
                continue
            rows.append(row)
            if on_row:
                on_row(row, p)
    finally:
        timer.cancel()
        p.stdin.close()  # type: ignore[union-attr]
        p.wait()
    return rows


# ---- fetch

def have(matchid: str) -> bool:
    """A demo or report of this match exists (ours, or the in-game download match730_<id>_...)."""
    names = [p.name for p in DEMOS.glob("*.dem*")] if DEMOS.exists() else []
    names += [p.name for p in MATCHES.glob("*.json")] if MATCHES.exists() else []
    return any(matchid in n for n in names)


def download(url: str) -> Path | None:
    """The replay server's .dem.bz2, unpacked into demos/ (ingest reads demos/*.dem). None if
    Valve no longer has it."""
    name = url.rsplit("/", 1)[-1].removesuffix(".bz2")
    dst = DEMOS / name
    DEMOS.mkdir(exist_ok=True)
    part = dst.with_suffix(".part")
    try:
        with urllib.request.urlopen(url, timeout=60) as r, open(part, "wb") as out:
            dec = bz2.BZ2Decompressor() if url.endswith(".bz2") else None
            while chunk := r.read(1 << 20):
                out.write(dec.decompress(chunk) if dec else chunk)
    except (OSError, EOFError, ValueError) as e:
        part.unlink(missing_ok=True)
        print("download failed:", url, e)
        return None
    part.replace(dst)
    return dst


def _gc(req: dict, out: dict) -> bool:
    """One helper run; new demos go to out['new']. False if it must stop (busy, expired)."""
    for row in helper("matches", req):
        if "token" in row:
            save_token(row["token"])  # Steam renewed it
        elif "busy" in row:
            out["busy"] = row["busy"]
            return False
        elif "error" in row:
            out["error"] = row["error"]
            if row.get("expired"):
                out["expired"] = True
                return False
        elif "matches" in row:
            for m in row["matches"]:
                if m["matchid"] and m["url"] and not have(m["matchid"]) and (f := download(m["url"])):
                    out["new"].append(f.name)
            out["seen"] = out.get("seen", 0) + len(row["matches"])
    return True


def fetch(force: bool = False, share: dict | None = None) -> dict:
    """Ask the GC for his recent matches (and queued share codes); download the demos we lack.
    Never raises; skips without a token, while CS2 runs, or within MIN_GAP unless due."""
    tok = token()
    with LOCK:
        st = load_state()
        if share:
            st.setdefault("codes", []).append(share)
        if not tok or st.get("expired"):
            st.pop("pending", None)
            save_state(st)
            return {"skip": "no token" if not tok else "expired"}
        if cs2_running():
            st["pending"] = st.get("pending") or force
            save_state(st)
            return {"skip": "cs2 running"}
        due = force or st.get("pending") or st.get("codes")
        if not due and time.time() - st.get("last", 0) < MIN_GAP:
            return {"skip": "recent"}
        st["last"] = time.time()
        save_state(st)
        codes = list(st.get("codes", []))
    out: dict = {"new": []}
    ok = _gc({"token": tok}, out)
    done = []
    for c in codes if ok else []:
        if not _gc({"token": token(), "share": c}, out):
            break
        done.append(c)
    with LOCK:
        st = load_state()
        st["codes"] = [c for c in st.get("codes", []) if c not in done]
        if not st["codes"]:
            st.pop("codes")
        if out.get("expired"):
            st["expired"] = True
        if "busy" not in out:
            st.pop("pending", None)
        st["result"] = out | {"at": time.time()}
        save_state(st)
    return out


# ---- triggers

def on_gsi(body: dict) -> None:
    """A match ended (GSI map.phase gameover in a GC mode, not a drill): its demo is due."""
    mp = body.get("map") or {}
    if mp.get("phase") != "gameover" or mp.get("mode") not in MODES:
        return
    try:
        if json.loads(ACTIVE.read_text()).get("drill") != "match":
            return  # a drill on our own server: no GC demo
    except (OSError, ValueError):
        pass
    with LOCK:
        st = load_state()
        if not st.get("pending"):
            st["pending"] = True
            save_state(st)


def upkeep() -> bool:
    """From the GUI's upkeep loop: a due fetch once CS2 is closed (ingest fetches, then analyzes).
    True if it started the ingest service."""
    with LOCK:
        st = load_state()
        if not (st.get("pending") or st.get("codes")) or token_state() != "ok" or cs2_running():
            return False
        if time.time() - st.get("kicked", 0) < KICK_GAP:
            return False
        st["kicked"] = time.time()
        save_state(st)
    subprocess.run(["systemctl", "--user", "start", "--no-block", INGEST], check=False, capture_output=True)
    return True


# ---- login

def qr_svg(url: str) -> str:
    """The QR code as an SVG data URL for the GUI (qrencode); empty if qrencode is missing."""
    try:
        svg = subprocess.run(["qrencode", "-t", "SVG", "-m", "2", "-o", "-", url], capture_output=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return "data:image/svg+xml;base64," + base64.b64encode(svg).decode() if svg else ""


def qr_text(url: str) -> str:
    try:
        return subprocess.run(["qrencode", "-t", "ANSIUTF8", url], capture_output=True, text=True, timeout=10).stdout or url
    except (OSError, subprocess.TimeoutExpired):
        return url


def _end(rows: list[dict]) -> str | None:
    """Store the token from a login run; the error, or None when logged in."""
    for row in rows:
        if "token" in row:
            save_token(row["token"])
            return None
    return next((str(r["error"]) for r in rows if "error" in r), "no token")


def login_cli(password: bool = False, ask: Callable[[str], str] = input, secret: Callable[[str], str] = getpass.getpass) -> int:
    req: dict = {"qr": True}
    if password:
        req = {"account": ask("Steam account name: ").strip(), "password": secret("Password (used once, not stored): ")}

    def on(row: dict, p: subprocess.Popen) -> None:
        if "qr" in row:
            print(qr_text(row["qr"]))
            print("Steam app > Steam Guard (shield) > Scan a QR code, then Approve.", flush=True)
        elif row.get("scanned") or row.get("need") == "approve":
            print("Approve the login in the Steam app.", flush=True)
        elif row.get("need") == "code":
            p.stdin.write(ask("Steam Guard code: ") + "\n")  # type: ignore[union-attr]
            p.stdin.flush()  # type: ignore[union-attr]

    err = _end(helper("login", req, on, LOGIN_LIMIT))
    print(f"login failed: {err}" if err else f"Logged in. Token kept in {TOKEN} (only the token, mode 0600).")
    return 1 if err else 0


def start_login() -> None:
    """GUI button 'Connect Steam for match demos': a QR login in the background; status() shows it."""
    with LOCK:
        if _LOGIN.get("state") in ("starting", "waiting", "scanned"):
            return
        _LOGIN.clear()
        _LOGIN.update(state="starting", since=time.time())
    threading.Thread(target=_gui_login, daemon=True).start()


def _gui_login() -> None:
    def on(row: dict, _p: subprocess.Popen) -> None:
        if "qr" in row:
            _LOGIN.update(state="waiting", qr=qr_svg(row["qr"]))
        elif row.get("scanned"):
            _LOGIN["state"] = "scanned"

    err = _end(helper("login", {"qr": True}, on, LOGIN_LIMIT))
    _LOGIN.pop("qr", None)
    _LOGIN.update(state="error", error=err) if err else _LOGIN.update(state="ok")


def status() -> dict:
    """For the GUI's health: token ok/missing/expired, the running login, the last fetch."""
    st = load_state()
    return {"token": token_state(), "login": dict(_LOGIN), "due": bool(st.get("pending") or st.get("codes")),
            "last": st.get("result")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="coach.matchfetch", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("login").add_argument("--password", action="store_true", help="account + password instead of a QR code")
    sub.add_parser("fetch").add_argument("--force", action="store_true", help="now, not only every 20 minutes")
    sub.add_parser("code").add_argument("sharecode")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    if a.cmd == "login":
        return login_cli(a.password)
    if a.cmd == "status":
        print(json.dumps(status(), indent=1))
        return 0
    if a.cmd == "code":
        try:
            share = decode_sharecode(a.sharecode)
        except ValueError as e:
            print(e)
            return 2
        print(json.dumps(fetch(force=True, share=share)))
        return 0
    out = fetch(force=a.force)
    print(json.dumps(out))
    return 1 if out.get("error") or out.get("expired") else 0


if __name__ == "__main__":
    sys.exit(main())
