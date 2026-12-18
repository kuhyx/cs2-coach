# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Read the signed CS2 ledger: verified minutes on a day.

cs2-coach writes one row per verified session (``coach.ledger.credit``). Only a
row whose HMAC checks with the shared key counts; a forged or edited row is
skipped (logged). "Cannot check" (no key, unreadable file) raises, so the gate
decides what failing means: it fails CLOSED (stays locked).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from datetime import date
    from pathlib import Path

_logger: Final = logging.getLogger(__name__)


def signature(row: dict[str, object], key: bytes) -> str:
    """The HMAC every locker signs a ledger row with (``hmac`` left out)."""
    body = {k: v for k, v in row.items() if k != "hmac"}
    payload = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hmac.new(key, payload.encode(), hashlib.sha256).hexdigest()


KINDS: Final = ("credit", "void")
"""A ``void`` row takes back a credited session's ``active_min`` (cs2-coach
``coach.gamecredit``: a "match" Valve's match list never had, kuhy 2026-12-18)."""


def verified_rows(ledger: Path, key_file: Path) -> list[dict[str, object]]:
    """Every signed ``credit`` or ``void`` row. A missing ledger is no rows; no key raises."""
    key = key_file.read_bytes().strip()
    if not key:
        raise ValueError(f"empty key {key_file}")
    if not ledger.exists():
        return []
    rows = json.loads(ledger.read_text(encoding="utf-8"))["entries"]
    out = []
    for row in rows:
        if not isinstance(row, dict) or row.get("kind") not in KINDS:
            continue
        stored = row.get("hmac")
        if isinstance(stored, str) and hmac.compare_digest(stored, signature(row, key)):
            out.append(row)
        else:
            _logger.warning("skipping an unsigned or edited row %r", row.get("entry_id"))
    return out


def minutes_by_day(ledger: Path, key_file: Path, drill: str | None = None) -> dict[str, int]:
    """Verified active minutes per day (ISO date), summed over sessions (one row each), less
    the minutes ``void`` rows take back (a day never goes below 0).

    ``drill``: only that session's rows (``MATCH``: the game minutes, ``_games``).
    """
    total: dict[str, int] = {}
    seen: set[object] = set()
    for row in verified_rows(ledger, key_file):
        detail, day = row.get("detail"), row.get("day")
        if not isinstance(detail, dict) or not isinstance(day, str) or row.get("entry_id") in seen:
            continue
        if drill is not None and detail.get("drill") != drill:
            continue
        seen.add(row.get("entry_id"))
        minutes = detail.get("active_min")
        if isinstance(minutes, int) and minutes > 0:
            sign = -1 if row.get("kind") == "void" else 1
            total[day] = max(0, total.get(day, 0) + sign * minutes)
    return total


def minutes_on(day: date, ledger: Path, key_file: Path) -> int:
    """Verified active minutes on ``day``."""
    return minutes_by_day(ledger, key_file).get(day.isoformat(), 0)
