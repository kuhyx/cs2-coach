"""A cold CS2 loads while the drill server boots (coach.earlycs2, review 1798830694)."""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from coach import aborting, cs2ctl, earlycs2, gui_data, launch, peekserver, rejoin
from coach import practice as P
from coach.launch import PracticeError

COLD = earlycs2.cold  # before conftest stubs it


@pytest.fixture
def did(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list:
    """A server drill's cold start with no Steam, CS2, server or video of his; what the coach did, in order."""
    did: list = []
    t = {"id": None, "map": "de_dust2", "mode": "casual", "modes": None, "exec": None, "cmd": None}
    monkeypatch.setattr(P, "DATA", tmp_path)
    monkeypatch.setattr(P, "ACTIVE", tmp_path / "active.json")
    monkeypatch.setattr(P, "SAMPLES", tmp_path / "samples.jsonl")
    monkeypatch.setattr(P, "_target", lambda d, server=True, avoid=(): t | {"server": "flashes" if server else None})
    monkeypatch.setattr(P, "_launch", lambda x: did.append(("launch", x["server"])) or "launched")
    monkeypatch.setattr(P.leadin, "pick", lambda drill, i, day, part: (drill(i), 10, day, None))
    monkeypatch.setattr(P.refill, "more", lambda *a: False)
    monkeypatch.setattr(P.recording, "start", lambda a: None)
    monkeypatch.setattr(P.recording, "stop", lambda: None)
    monkeypatch.setattr(P, "_credit", lambda a, ev: None)
    monkeypatch.setattr(P, "evidence", lambda a, now=None: {"seen_map": False})
    monkeypatch.setattr(cs2ctl, "set_session_cfg", lambda name: None)
    monkeypatch.setattr(cs2ctl, "cs2_running", lambda: False)
    monkeypatch.setattr(earlycs2, "cold", COLD)
    monkeypatch.setattr(earlycs2, "ask_steam", lambda drill: did.append(("steam", drill)))
    monkeypatch.setattr(peekserver, "boot", lambda *a, **o: did.append(("boot", a[0])) or "sid")
    monkeypatch.setattr(peekserver, "stop", lambda: None)
    monkeypatch.setattr(launch, "_join_later", lambda url, drill: did.append(("join", drill)))
    monkeypatch.setattr(rejoin, "stop_joins", lambda: None)
    monkeypatch.setattr(aborting, "close", lambda a: did.append(("close", a["started"])))
    monkeypatch.setattr(aborting, "_close", lambda started, aborted: did.append(("closed", started)))
    return did


def steps(did: list) -> list:
    return [d[0] for d in did]


def boot_with(monkeypatch: pytest.MonkeyPatch, did: list, then) -> None:  # noqa: ANN001
    monkeypatch.setattr(peekserver, "boot", lambda *a, **o: did.append(("boot", a[0])) or then())


def test_cs2_is_asked_for_before_the_server_and_joins_after_it(did: list) -> None:
    a = P.start("flashes")
    assert did == [("steam", "flashes"), ("boot", "flashes"), ("join", "flashes")]
    assert (a["how"], a["server"]) == ("launched", "sid")
    assert not earlycs2.FILE.exists()
    gui_data.apply("abort", {})  # a session like any cold one: his Abort closes its CS2
    assert did[-1] == ("close", a["started"])


def test_a_cs2_already_up_is_launched_as_before(did: list, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cs2ctl, "cs2_running", lambda: True)
    P.start("flashes")
    assert did == [("boot", "flashes"), ("launch", "flashes")]


def test_his_abort_while_the_server_boots_closes_that_cs2(did: list, monkeypatch: pytest.MonkeyPatch) -> None:
    boot_with(monkeypatch, did, lambda: P.abort(his=True))
    before = time.time()
    with pytest.raises(PracticeError, match="aborted"):
        P.start("flashes")
    assert steps(did) == ["steam", "boot", "close"]
    assert before <= did[-1][1] <= time.time()  # from when Steam was asked
    assert P._load_active() is None and not earlycs2.FILE.exists()


def test_the_locks_abort_while_the_server_boots_leaves_cs2(did: list, monkeypatch: pytest.MonkeyPatch) -> None:
    boot_with(monkeypatch, did, P.abort)
    with pytest.raises(PracticeError, match="aborted"):
        P.start("flashes")
    assert steps(did) == ["steam", "boot"] and not earlycs2.FILE.exists()


def test_an_abort_before_the_ask_asks_steam_for_nothing(did: list, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(P.refill, "more", lambda *a: aborting.note(True))  # between the click and the boot
    with pytest.raises(PracticeError, match="aborted"):
        P.start("flashes")
    assert did == [] and not earlycs2.FILE.exists()


def test_no_server_closes_the_early_cs2_and_starts_the_console_version(did: list,
                                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    boot_with(monkeypatch, did, lambda: None)
    a = P.start("flashes")
    assert steps(did) == ["steam", "boot", "closed", "launch"]
    assert did[-1] == ("launch", None) and a["server"] is None and not earlycs2.FILE.exists()


def test_a_start_that_fails_leaves_nothing_for_a_later_abort(did: list, monkeypatch: pytest.MonkeyPatch) -> None:
    boot_with(monkeypatch, did, lambda: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        P.start("flashes")
    assert earlycs2.booting() is None


def test_what_a_start_that_died_left_is_ignored(did: list) -> None:
    earlycs2.FILE.write_text(repr(time.time() - earlycs2.STALE_S - 1))
    assert earlycs2.booting() is None and not earlycs2.FILE.exists()
    gui_data.apply("abort", {})
    assert did == []
