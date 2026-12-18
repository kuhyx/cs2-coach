"""Signed credit rows for the CS2 lock (cs2-guard), one per verified session plus top-ups;
"void" rows take a session's minutes back (a "match" Valve never had, coach.gamecredit).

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


def credit(a: dict, ev: dict, already: int = 0) -> int | None:
    """Credit the measured minutes of session `a` not yet credited; returns the new total.

    The first row of a session carries its minutes so far; while the player
    stays on, each later call appends a top-up row with only the new minutes
    (append-only, so the lock sums detail.active_min over a day's rows).
    None: no key, nothing can be signed.
    """
    key = _key()
    if key is None:
        return None
    total = int(ev["active_min"])
    if total <= already:
        return already
    base = f"drill:{a['date']}:{a['drill']}:{int(a['started'])}"
    row = {
        "entry_id": base if already == 0 else f"{base}:{total}",
        "kind": "credit",
        "day": a["date"],
        "created_at": datetime.now().astimezone().isoformat(),
        "amount": 1 if already == 0 else 0,
        "device": socket.gethostname(),
        "detail": {
            "drill": a["drill"], "minutes": int(a.get("minutes") or 0),
            "active_min": total - already, "session_min": total, "shots": int(ev["shots"]),
            "map": a.get("map") or a.get("mode") or "", "started_at": int(a["started"]),
            "ended_at": int(datetime.now().timestamp()),
        } | ({} if ev.get("verified", True) else {"short": True}),  # minutes only: no drill done
    }
    _append(row, key)
    return total


def _append(row: dict, key: bytes) -> bool:
    """Sign `row` and add it unless a row with its entry_id is there. True if it was added."""
    row["hmac"] = signature(row, key)
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with open(LEDGER.with_suffix(".lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        rows = _read(LEDGER)
        if any(r.get("entry_id") == row["entry_id"] for r in rows):
            return False
        tmp = LEDGER.with_suffix(".tmp")
        tmp.write_text(json.dumps({"entries": [*rows, row]}, indent=1))
        tmp.replace(LEDGER)
    return True


def signed() -> list[dict]:
    """Every row whose signature checks (credits and voids); none without the key."""
    key = _key()
    if key is None:
        return []
    return [r for r in _read(LEDGER) if isinstance(r.get("hmac"), str) and isinstance(r.get("detail"), dict)
            and hmac.compare_digest(r["hmac"], signature(r, key))]


def add(entry_id: str, kind: str, day: str, detail: dict) -> bool:
    """One signed row of `kind` ("credit": minutes paid; "void": minutes taken back, the lock
    subtracts them) with `detail` (drill, active_min, ...). False if it was there or no key."""
    key = _key()
    if key is None:
        return False
    row = {"entry_id": entry_id, "kind": kind, "day": day, "created_at": datetime.now().astimezone().isoformat(),
           "amount": int(kind == "credit"), "device": socket.gethostname(), "detail": detail}
    return _append(row, key)


def done(day: str, path: Path | None = None) -> set[str]:
    """Drill ids with a correctly signed credit on `day` (a short session's minutes: not done)."""
    key = _key()
    if key is None:
        return set()
    return {r["detail"]["drill"] for r in _read(path or LEDGER)
            if r.get("kind") == "credit" and r.get("day") == day and isinstance(r.get("detail"), dict)
            and not r["detail"].get("short")
            and isinstance(r.get("hmac"), str) and hmac.compare_digest(r["hmac"], signature(r, key))}
