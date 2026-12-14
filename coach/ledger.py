"""Signed credit rows for the CS2 lock (cs2-guard), one per verified drill session.

Same shape and signature as every other guard's ledger (earned_time reads them
all with one reader): {"entries": [row, ...]}, each row HMAC-SHA256 signed
with the shared key over its canonical JSON (sort_keys, no spaces), "hmac"
left out. The lock trusts only rows whose signature checks.
"""
from __future__ import annotations

import fcntl
import hashlib
import hmac
import json
import socket
from datetime import datetime
from pathlib import Path

KEY_FILE = Path("/etc/workout-locker/hmac.key")
LEDGER = Path.home() / ".local" / "share" / "cs2_guard" / "ledger.json"


def signature(row: dict, key: bytes) -> str:
    body = {k: v for k, v in row.items() if k != "hmac"}
    payload = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hmac.new(key, payload.encode(), hashlib.sha256).hexdigest()


def _key() -> bytes | None:
    try:
        return KEY_FILE.read_bytes().strip() or None
    except OSError:
        return None


def _read(path: Path) -> list[dict]:
    try:
        rows = json.loads(path.read_text())["entries"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return [r for r in rows if isinstance(r, dict)]


def credit(a: dict, ev: dict) -> bool:
    """Append the credit for verified session `a` (once per session). False if it cannot be signed."""
    key = _key()
    if key is None:
        return False
    row = {
        "entry_id": f"drill:{a['date']}:{a['drill']}:{int(a['started'])}",
        "kind": "credit",
        "day": a["date"],
        "created_at": datetime.now().astimezone().isoformat(),
        "amount": 1,
        "device": socket.gethostname(),
        "detail": {
            "drill": a["drill"], "minutes": int(a.get("minutes") or 0),
            "active_min": int(ev["active_min"]), "shots": int(ev["shots"]),
            "map": a.get("map") or a.get("mode") or "", "started_at": int(a["started"]),
            "ended_at": int(datetime.now().timestamp()),
        },
    }
    row["hmac"] = signature(row, key)
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with open(LEDGER.with_suffix(".lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        rows = _read(LEDGER)
        if any(r.get("entry_id") == row["entry_id"] for r in rows):
            return True
        tmp = LEDGER.with_suffix(".tmp")
        tmp.write_text(json.dumps({"entries": [*rows, row]}, indent=1))
        tmp.replace(LEDGER)
    return True


def done(day: str, path: Path | None = None) -> set[str]:
    """Drill ids with a correctly signed credit on `day`."""
    key = _key()
    if key is None:
        return set()
    return {r["detail"]["drill"] for r in _read(path or LEDGER)
            if r.get("kind") == "credit" and r.get("day") == day and isinstance(r.get("detail"), dict)
            and isinstance(r.get("hmac"), str) and hmac.compare_digest(r["hmac"], signature(r, key))}
