"""The Steam login for coach.matchfetch: in the GUI ('Connect Steam for match demos') and the CLI.

kuhy has no Steam mobile app (2026-12-16: "I dont have a steam app and ability to scan a qr
code"), so the GUI asks for his account name and password, then the Steam Guard code Steam
mails him. A QR code for the app is the second choice. The password goes to the helper once,
on its stdin: never stored, logged or shown back; only the refresh token is kept
(matchfetch.save_token).

GUI states (state()): idle, starting, waiting (a QR code) / scanned, approve (tap in the app),
code (type the mailed code; `email` is the mail's domain, `retry` after a wrong one), checking
(the code went to Steam), link (click the link in the mail), ok, error.
"""
from __future__ import annotations

import base64
import getpass
import subprocess
import threading
import time
from collections.abc import Callable

from coach import matchfetch as mf

LOGIN_LIMIT = 300        # s, a login (the helper's own timeout is 180 s; a mailed code takes a while)
LOCK = threading.Lock()
_LOGIN: dict = {"state": "idle"}
_RUN: dict = {"n": 0}    # the running login: its number and helper process (to answer, or kill)


def qr_svg(url: str) -> str:
    """The QR code as an SVG data URL for the GUI (qrencode); empty if qrencode is missing."""
    try:
        svg = subprocess.run(["qrencode", "-t", "SVG", "-m", "2", "-o", "-", url], check=False, capture_output=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return "data:image/svg+xml;base64," + base64.b64encode(svg).decode() if svg else ""


def qr_text(url: str) -> str:
    try:
        return subprocess.run(["qrencode", "-t", "ANSIUTF8", url], check=False, capture_output=True, text=True, timeout=10).stdout or url
    except (OSError, subprocess.TimeoutExpired):
        return url


def _end(rows: list[dict]) -> str | None:
    """Store the token from a login run; the error, or None when logged in."""
    for row in rows:
        if "token" in row:
            mf.save_token(row["token"])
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
        elif row.get("need") == "link":
            print("Open the mail from Steam and click its link.", flush=True)
        elif row.get("need") == "code":
            where = f"the code Steam mailed to your {row['email']} address" if isinstance(row.get("email"), str) else "the Steam Guard code"
            p.stdin.write(ask(("Wrong code. " if row.get("retry") else "") + f"Type {where}: ").strip() + "\n")  # type: ignore[union-attr]
            p.stdin.flush()  # type: ignore[union-attr]

    err = _end(mf.helper("login", req, on, LOGIN_LIMIT))
    print(f"login failed: {err}" if err else f"Logged in. Token kept in {mf.TOKEN} (only the token, mode 0600).")
    return 1 if err else 0


def state() -> dict:
    return dict(_LOGIN)


def start_login(account: str = "", password: str = "") -> None:
    """Account + password (then a mailed code), or with neither a QR code; in the background.
    A new start replaces a running login."""
    account = account.strip()
    req = {"account": account, "password": password} if account and password else {"qr": True}
    with LOCK:
        _stop()
        _LOGIN.clear()
        _LOGIN.update(state="starting", since=time.time(), how="qr" if "qr" in req else "password")
        n = _RUN["n"]
    threading.Thread(target=_gui_login, args=(req, n), daemon=True).start()


def _stop() -> None:
    """Under LOCK: end the running login (its later rows and end are ignored)."""
    _RUN["n"] += 1
    p = _RUN.pop("p", None)
    if p:
        p.kill()


def cancel() -> None:
    with LOCK:
        _stop()
        _LOGIN.clear()
        _LOGIN["state"] = "idle"


def submit_code(code: str) -> bool:
    """The Steam Guard code he typed, to the waiting helper; False when no login waits for one."""
    code = "".join(code.split()).upper()  # Steam shows the codes upper case
    with LOCK:
        p = _RUN.get("p")
        if not code or not p or _LOGIN.get("state") != "code":
            return False
        try:
            p.stdin.write(code + "\n")
            p.stdin.flush()
        except (OSError, ValueError):
            return False
        _LOGIN["state"] = "checking"
    return True


def _gui_login(req: dict, n: int) -> None:
    def on(row: dict, p: subprocess.Popen) -> None:
        svg = qr_svg(row["qr"]) if "qr" in row else ""
        with LOCK:
            if _RUN["n"] != n:  # replaced or cancelled before its first row
                p.kill()
                return
            _RUN["p"] = p
            need = row.get("need")
            if "qr" in row:
                _LOGIN.update(state="waiting", qr=svg)
            elif row.get("scanned"):
                _LOGIN["state"] = "scanned"
            elif need in ("approve", "link"):
                _LOGIN["state"] = need
            elif need == "code":
                _LOGIN.update(state="code", email=row.get("email") or False, retry=bool(row.get("retry")))

    err = _end(mf.helper("login", req, on, LOGIN_LIMIT))
    with LOCK:
        if _RUN["n"] != n:
            return
        _RUN.pop("p", None)
        _LOGIN.pop("qr", None)
        _LOGIN.update(state="error", error=err) if err else _LOGIN.update(state="ok")
