# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The inotify flag on a temporary directory; a failed watch degrades to polling."""
from __future__ import annotations

import os
from types import SimpleNamespace

import pytest

from cs2_guard import _watch
from cs2_guard._watch import DirWatcher


def test_a_watched_name_raises_the_flag(tmp_path) -> None:
    watcher = DirWatcher(tmp_path, {"ledger.json"})
    try:
        (tmp_path / "other.json").write_text("{}")
        (tmp_path / "ledger.json.tmp").write_text("{}")
        (tmp_path / "ledger.json.tmp").rename(tmp_path / "ledger.json")
        assert watcher.changed.wait(timeout=5)
    finally:
        watcher.close()


def test_other_names_do_not(tmp_path) -> None:
    watcher = DirWatcher(tmp_path, {"ledger.json"})
    sentinel = DirWatcher(tmp_path, None)
    try:
        (tmp_path / "other.json").write_text("{}")
        assert sentinel.changed.wait(timeout=5)  # the event was delivered to both
        assert not watcher.changed.wait(timeout=0.2)
    finally:
        watcher.close()
        sentinel.close()


def test_close_is_idempotent(tmp_path) -> None:
    watcher = DirWatcher(tmp_path / "made" / "here", None)
    assert (tmp_path / "made" / "here").is_dir()
    watcher.close()
    watcher.close()
    assert watcher._fd == watcher._stop_read == watcher._stop_write == -1


def test_an_unusable_directory_polls_only(tmp_path, caplog) -> None:
    (tmp_path / "file").write_text("")
    watcher = DirWatcher(tmp_path / "file" / "dir", {"ledger.json"})
    assert watcher._thread is None and watcher._fd == -1
    assert "polling only" in caplog.text
    watcher.close()


class FakeLibc:
    def __init__(self, init_fd: int, add_result: int) -> None:
        self.init_fd, self.add_result = init_fd, add_result

    def inotify_init1(self, _flags: int) -> int:
        return self.init_fd

    def inotify_add_watch(self, _fd: int, _path: bytes, _mask: int) -> int:
        return self.add_result


def fake_ctypes(libc: FakeLibc) -> SimpleNamespace:
    return SimpleNamespace(CDLL=lambda _name, use_errno: libc, get_errno=lambda: 28)


def test_no_inotify_instance_raises(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(_watch, "ctypes", fake_ctypes(FakeLibc(-1, 0)))
    with pytest.raises(OSError, match="inotify_init1"):
        DirWatcher._add_watch(tmp_path)


def test_a_refused_watch_closes_the_instance(monkeypatch, tmp_path, caplog) -> None:
    read_end, write_end = os.pipe()
    os.close(write_end)
    monkeypatch.setattr(_watch, "ctypes", fake_ctypes(FakeLibc(read_end, -1)))
    closed = []
    real_close = os.close

    def close(fd: int) -> None:
        closed.append(fd)
        real_close(fd)

    monkeypatch.setattr(os, "close", close)
    watcher = DirWatcher(tmp_path, None)
    assert watcher._thread is None and "inotify_add_watch" in caplog.text
    assert closed == [read_end]  # the half-made instance was closed
    watcher.close()
