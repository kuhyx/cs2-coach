# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Ledger rows and the lock's tracker facts as crdt_sync records, and back.

One record per ledger row, its id the row's ``entry_id``; the one field is the row as JSON
**without the hmac**: each PC signs with its own key. The clock stamp comes from the row's own
``created_at``, never from the wall clock, so an unchanged ledger is pushed as the same text.

One more record, ``TRACKER_ID``: what ``_drills`` reads of the coach's tracker (the hours he set, each
session's score), so a PC without the coach's data asks the same minutes of a day.
"""

from __future__ import annotations

from datetime import datetime
import json
import logging
import socket
from typing import TYPE_CHECKING, Any, Final

from crdt_sync import Hlc, Record

from cs2_guard._ledger import KINDS

if TYPE_CHECKING:
    from pathlib import Path

    from crdt_sync import Log

_logger: Final = logging.getLogger(__name__)
FIELD: Final = "entry"
TRACKER_ID: Final = "tracker"


def millis(row: dict[str, Any]) -> int:
    """The row's ``created_at`` in ms; 0 for one that does not parse."""
    try:
        return int(datetime.fromisoformat(str(row.get("created_at"))).timestamp() * 1000)
    except ValueError:
        return 0


def _record(name: str, value: object, stamp: Hlc) -> Record:
    return Record(id=name, fields={FIELD: (json.dumps(value, sort_keys=True), stamp)})


def records(rows: list[dict[str, Any]]) -> Log:
    """Every verified row as one record."""
    return {
        str(row["entry_id"]): _record(
            str(row["entry_id"]), {k: v for k, v in row.items() if k != "hmac"},
            Hlc(wall_time_ms=millis(row), counter=0, node_id=str(row.get("device"))))
        for row in rows
    }


def _session(row: dict[str, Any]) -> dict[str, Any]:
    """The part of a session the gates judge (``coach.weekhours.gate_passed``)."""
    out = {k: row[k] for k in ("drill", "date", "value") if k in row}
    log = (row.get("evidence") or {}).get("log")
    if isinstance(log, dict) and log.get("countable") is False:
        out["evidence"] = {"log": {"countable": False}}
    return out


def tracker_record(tracker: Path) -> Log:
    """This PC's tracker facts as one record, stamped with the file's time; none without a tracker."""
    if not tracker.exists():
        return {}
    held = json.loads(tracker.read_text(encoding="utf-8"))
    settings = held.get("settings") or {}
    facts = {"settings": {k: settings[k] for k in ("start_date", "week_drills_h") if k in settings},
             "sessions": [_session(s) for s in held.get("sessions", [])]}
    stamp = Hlc(wall_time_ms=tracker.stat().st_mtime_ns // 1_000_000, counter=0, node_id=socket.gethostname())
    return {TRACKER_ID: _record(TRACKER_ID, facts, stamp)}


def _value(record: Record) -> dict[str, Any] | None:
    held = record.fields.get(FIELD)
    try:
        value = None if record.deleted or held is None else json.loads(str(held[0]))
    except ValueError:
        value = None
    return value if isinstance(value, dict) else None


def rows(log: Log) -> list[dict[str, Any]]:
    """The ledger rows a merged log holds; a record that is no row is named and left out."""
    out = []
    for record in log.values():
        if record.id == TRACKER_ID:
            continue
        row = _value(record)
        if (row is None or row.get("entry_id") != record.id or row.get("kind") not in KINDS
                or not isinstance(row.get("day"), str) or not isinstance(row.get("detail"), dict)):
            _logger.warning("sync record %r is no ledger row; left out", record.id)
            continue
        out.append(row)
    return out


def tracker_facts(log: Log) -> dict[str, Any] | None:
    """The newest tracker facts of any PC; ``None`` when the log holds none."""
    record = log.get(TRACKER_ID)
    return None if record is None else _value(record)
