# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The ledger sync: two PCs with two keys and one remote kept in a folder."""

from __future__ import annotations

import json
from pathlib import Path

import crdt_sync
from crdt_sync import Argon2Params, Hlc, Record
import pytest

from cs2_guard import _cli, _drills, _ledger, _sync, _sync_auth, _sync_records, _verdict

CHEAP = Argon2Params(memory_kib=8, iterations=1, parallelism=1)


class DirStore:
    """A ``crdt_sync.RemoteStore`` whose files live under one folder."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.puts: list[str] = []

    def list_directory(self, path: str) -> list[str]:
        folder = self.root / path
        return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []

    def get_file_text(self, path: str) -> str | None:
        file = self.root / path
        return file.read_text() if file.is_file() else None

    def put_file_text(self, path: str, text: str, *, message: str) -> None:
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        self.puts.append(path)

    def delete_file(self, path: str, *, message: str = "") -> None:
        (self.root / path).unlink(missing_ok=True)

    def can_access_remote(self) -> bool:
        return True


class Pcs:
    """Two PCs; ``use`` makes one of them this PC."""

    def __init__(self, tmp: Path, patch: pytest.MonkeyPatch) -> None:
        self.tmp, self.patch, self.store = tmp, patch, DirStore(tmp / "remote")

    def use(self, name: str) -> Path:
        home = self.tmp / name
        home.mkdir(exist_ok=True)
        (home / "key").write_bytes(name.encode() * 16)
        self.patch.setattr(_verdict, "LEDGER", home / "ledger.json")
        self.patch.setattr(_verdict, "KEY_FILE", home / "key")
        self.patch.setattr(_drills, "TRACKER", home / "tracker.json")
        self.patch.setattr(_drills, "SYNCED_TRACKER", home / "synced.json")
        return home

    def sync(self) -> _sync.SyncResult:
        return _sync.sync(self.store, CHEAP)


@pytest.fixture
def pcs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Pcs:
    secret = tmp_path / "passphrase"
    secret.write_text("demo passphrase\n")
    monkeypatch.setattr(crdt_sync, "PASSWORD_FILE", secret)
    return Pcs(tmp_path, monkeypatch)


def row(entry: str, minutes: int, at: str, kind: str = "credit") -> dict[str, object]:
    return {"entry_id": entry, "kind": kind, "day": "2026-12-21", "created_at": at, "amount": 1,
            "device": "pc", "detail": {"drill": "dm", "active_min": minutes}}


def credit(home: Path, *rows: dict[str, object]) -> None:
    _ledger.merge(home / "ledger.json", home / "key", list(rows))


def minutes(home: Path) -> dict[str, int]:
    return _ledger.minutes_by_day(home / "ledger.json", home / "key")


def test_the_minutes_of_one_pc_count_on_the_other(pcs: Pcs) -> None:
    a = pcs.use("a")
    credit(a, row("late", 30, "2026-12-21T18:00:00+01:00", "void"), row("odd", 1, "x"))
    assert pcs.sync() == _sync.SyncResult(ok=True, merged=0, reason="pushed 2 rows, took 0")
    b = pcs.use("b")
    assert pcs.sync().merged == 2
    credit(b, row("early", 50, "2026-12-21T17:00:00+01:00"))
    assert pcs.sync().ok
    pcs.use("a")
    assert pcs.sync().merged == 1
    assert minutes(a) == minutes(b) == {"2026-12-21": 21}  # the void stays after its credit
    held = [r["entry_id"] for r in json.loads((a / "ledger.json").read_text())["entries"]]
    assert held == ["odd", "early", "late"]
    assert "active_min" not in "".join(p.read_text() for p in pcs.store.root.rglob("*") if p.is_file())


def test_nothing_new_writes_nothing(pcs: Pcs) -> None:
    a = pcs.use("a")
    credit(a, row("one", 5, "2026-12-21T17:00:00+01:00"))
    pcs.sync()
    before = (a / "ledger.json").read_bytes()
    pcs.store.puts.clear()
    assert pcs.sync().merged == 0
    assert (a / "ledger.json").read_bytes() == before
    assert pcs.store.puts == []


def test_a_pc_without_a_tracker_gets_the_facts_of_the_other(pcs: Pcs) -> None:
    a = pcs.use("a")
    short = {"drill": "x", "date": "2026-12-20", "value": 1, "evidence": {"log": {"countable": False}, "shots": 9}}
    full = {"drill": "x", "date": "2026-12-21", "value": 2, "map": "m"}
    tracker = {"settings": {"week_drills_h": {"2026-12-21": 6}, "theme": "dark"}, "sessions": [short, full]}
    (a / "tracker.json").write_text(json.dumps(tracker))
    assert pcs.sync().ok
    assert not (a / "synced.json").exists()
    b = pcs.use("b")
    assert pcs.sync().ok
    assert json.loads((b / "synced.json").read_text()) == {
        "settings": {"week_drills_h": {"2026-12-21": 6}},
        "sessions": [{"drill": "x", "date": "2026-12-20", "value": 1, "evidence": {"log": {"countable": False}}},
                     {"drill": "x", "date": "2026-12-21", "value": 2}]}
    (b / "sync_state.json").unlink()
    assert pcs.sync().ok  # the same facts again


def test_a_failed_write_is_asked_for_again(pcs: Pcs, monkeypatch: pytest.MonkeyPatch) -> None:
    credit(pcs.use("a"), row("one", 5, "2026-12-21T17:00:00+01:00"))
    pcs.sync()
    b = pcs.use("b")
    with monkeypatch.context() as patch:
        def full(*_a: object) -> int:
            raise OSError("disk full")
        patch.setattr(_ledger, "merge", full)
        assert pcs.sync() == _sync.SyncResult(ok=False, merged=0, reason="sync failed: disk full")
    assert pcs.sync().merged == 1
    assert minutes(b) == {"2026-12-21": 5}


def test_records_that_are_no_rows_are_left_out(caplog: pytest.LogCaptureFixture) -> None:
    stamp = Hlc(wall_time_ms=0, counter=0, node_id="x")
    log = {"bad": Record(id="bad", fields={"entry": ("{", stamp)}), "none": Record(id="none", fields={})}
    assert _sync_records.rows(log) == []
    assert "'bad' is no ledger row" in caplog.text


def test_no_config_is_off_and_the_command_says_so(pcs: Pcs, capsys, monkeypatch: pytest.MonkeyPatch) -> None:
    pcs.use("a")
    config = pcs.tmp / "firebase.json"
    monkeypatch.setattr(crdt_sync, "CONFIG_FILE", config)
    assert _cli.main(["sync"]) == 0
    assert "this PC does not sync" in capsys.readouterr().out
    config.write_text("{}")

    def refused() -> object:
        raise crdt_sync.FirebaseAuthError("no session")

    monkeypatch.setattr(_sync_auth, "connect", refused)
    assert _cli.main(["sync"]) == 1
    assert capsys.readouterr().out == "sync failed: no session\n"
