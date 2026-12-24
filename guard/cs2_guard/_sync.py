# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The CS2 ledger on every PC: pushed to Firebase and merged from it (crdt_sync).

kuhy, 2026-12-24: practice done on the desktop still showed as owed on the laptop, whose ledger
was empty. ``cs2-guard sync`` (``cs2-guard-sync.service``: when the ledger changes, and every 5
minutes) pushes this PC's verified rows and takes the others', as book-guard's does.

* One record per row, never a balance: minutes, bank and owed are derived from the rows.
* A row of another PC is signed again here (``_ledger.merge``): each PC has its own hmac key. The
  trust is in the channel, sealed with the shared crdt-sync passphrase (``devices-e2e``).
* The sync never decides the gate: a failure is a warning, the local file is judged as before.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import logging
from typing import TYPE_CHECKING, Final

import crdt_sync
from crdt_sync import (
    ConfigError,
    E2eLockedError,
    FileSyncStateStore,
    FirebaseAuthError,
    LogCodec,
    RemoteSyncError,
    RevisionTracking,
    SyncTarget,
    dump_log,
    load_device_identity,
    load_log,
    open_encrypted_client,
    sync_log,
)

from cs2_guard import _drills, _ledger, _sync_auth, _sync_records, _verdict

if TYPE_CHECKING:
    from pathlib import Path

    from crdt_sync import Argon2Params, Log, RemoteStore

_logger: Final = logging.getLogger(__name__)
PREFIX: Final = "cs2-guard-sync/devices"
"""The plain prefix never holds a log; the sealed one is ``devices-e2e``."""


@dataclass(frozen=True)
class SyncResult:
    """``merged`` rows came in; ``ok`` is false only for a failure."""

    ok: bool
    merged: int
    reason: str


def _take(ledger: Path, state: Path, merged: Log) -> int:
    """Write what the other PCs had. A failed write forgets what crdt_sync saw, so it asks again."""
    try:
        facts = _sync_records.tracker_facts(merged)
        if facts is not None and not _drills.TRACKER.exists():
            text = json.dumps(facts, sort_keys=True)
            synced = _drills.SYNCED_TRACKER
            if not synced.exists() or synced.read_text(encoding="utf-8") != text:
                tmp = synced.with_suffix(".tmp")
                tmp.write_text(text, encoding="utf-8")
                tmp.replace(synced)
        return _ledger.merge(ledger, _verdict.KEY_FILE, _sync_records.rows(merged))
    except OSError:
        state.unlink(missing_ok=True)
        raise


def sync(client: RemoteStore | None = None, params: Argon2Params | None = None) -> SyncResult:
    """Push this PC's rows and take the others'. Never raises. ``client``, ``params``: for tests."""
    ledger = _verdict.LEDGER
    folder, state = ledger.parent, ledger.with_name("sync_state.json")
    try:
        if client is None:
            if not crdt_sync.CONFIG_FILE.is_file():
                return SyncResult(ok=True, merged=0, reason=f"no {crdt_sync.CONFIG_FILE}: this PC does not sync")
            client = _sync_auth.connect()
        folder.mkdir(parents=True, exist_ok=True)
        local = _sync_records.records(_ledger.verified_rows(ledger, _verdict.KEY_FILE))
        store, layout = open_encrypted_client(
            client, PREFIX, passphrase=crdt_sync.PASSWORD_FILE.read_text(encoding="utf-8").strip(),
            params=params, state_dir=folder / "e2e")
        merged = sync_log(
            SyncTarget(client=store, device_id=load_device_identity(folder / ".device_id").device_id,
                       path_prefix=layout.prefix),
            local | _sync_records.tracker_record(_drills.TRACKER),
            LogCodec(encode=dump_log, decode=load_log, filename="ledger.json",
                     commit_message="cs2-guard: update ledger"),
            RevisionTracking(state_store=FileSyncStateStore(state), revs_path=layout.revs_path))
        added = _take(ledger, state, merged)
    except (ConfigError, FirebaseAuthError, RemoteSyncError, E2eLockedError, OSError, ValueError, KeyError) as exc:
        _logger.warning("ledger sync failed, the local file decides: %s", exc)
        return SyncResult(ok=False, merged=0, reason=f"sync failed: {exc}")
    return SyncResult(ok=True, merged=added, reason=f"pushed {len(local)} rows, took {added}")
