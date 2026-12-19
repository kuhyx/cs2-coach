"""coach.cliplock: held only by a live pid; conftest points LOCK into tmp_path."""
from __future__ import annotations

import os

from coach import cliplock


def test_take_hold_drop(tmp_path) -> None:
    assert cliplock.LOCK == tmp_path / "clips.lock"
    assert not cliplock.recording()
    assert cliplock.take()
    assert cliplock.holder() == os.getpid() and cliplock.recording()
    assert not cliplock.take()  # held by a live job (this one)
    cliplock.drop()
    assert not cliplock.LOCK.exists()


def test_dead_or_junk_holder_is_free(tmp_path) -> None:
    cliplock.LOCK.write_text("999999999")
    assert cliplock.holder() is None
    cliplock.drop()  # not ours: left alone
    assert cliplock.LOCK.exists()
    cliplock.LOCK.write_text("junk")
    assert not cliplock.recording()
    assert cliplock.take()
