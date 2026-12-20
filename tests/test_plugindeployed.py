"""coach.plugindeployed: a plugin deployed from other sources is caught before the launch, not after
(review 1797770943, idea 1797770943-1). The server root is the test's tmp one (tests/conftest.py)."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from coach import (
    launch,
    peekserver,
    pluginbuild,
    plugindeployed,
    pluginready,
    serverdrills,
)

TRADE = json.loads((Path(__file__).resolve().parent.parent / "drills/drill/trade.json").read_text())


@pytest.fixture
def dll() -> Path:
    p = peekserver.plugin("trade")
    p.parent.mkdir(parents=True)
    return p


def test_the_build_file_wins(dll: Path) -> None:
    dll.write_bytes(b"MZ DrillBuild\x0caaaaaaaaaaaa")
    dll.with_suffix(".build").write_text("bbbbbbbbbbbb\n")
    assert plugindeployed.deployed(dll) == "bbbbbbbbbbbb"


def test_a_dll_without_one_is_read_for_its_metadata(dll: Path) -> None:
    dll.write_bytes(b"MZ\0DrillBuild\x0c0123456789ab\0")
    assert plugindeployed.deployed(dll) == "0123456789ab"
    dll.write_bytes(b"MZ")
    assert plugindeployed.deployed(dll) == ""  # a build without an id
    dll.unlink()
    assert plugindeployed.deployed(dll) is None  # not deployed: peekserver.usable's business


def test_only_a_checked_plugin_is_judged(dll: Path) -> None:
    assert plugindeployed.stale("peeks") is None and plugindeployed.stale("nosuchdrill") is None
    assert plugindeployed.stale("trade") is None  # no DLL
    dll.with_suffix(".build").write_text(pluginbuild.source_id("TradeDrill"))
    assert plugindeployed.stale("trade") is None and plugindeployed.ok("trade")


def test_an_old_build_is_the_offline_version(dll: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dll.with_suffix(".build").write_text("b870a7ab1284")
    want = pluginbuild.source_id("TradeDrill")
    assert plugindeployed.stale("trade") == {"plugin": "TradeDrill", "deployed": "b870a7ab1284", "source": want}
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(pluginready, "_send", lambda head, body: sent.append((head, body)))
    monkeypatch.setattr(peekserver, "usable", lambda drill: True)
    monkeypatch.setitem(serverdrills.DRILLS, "trade", replace(serverdrills.DRILLS["trade"], maps=lambda maps: maps))
    t = launch.target(TRADE)
    assert t.get("server") is None and t["cmd"].endswith(f"map {t['map']}")  # the console version
    assert sent == [("TradeDrill changed since its last deploy",
                     (f"TradeDrill changed since its last deploy (deployed b870a7ab1284, source {want}): run e2e.py "
                      "--deploy. This block is the offline version: a retake or deathmatch, staying close to a teammate."))]
    dll.with_suffix(".build").unlink()
    dll.write_bytes(b"MZ")
    assert not plugindeployed.ok("trade") and "(deployed (none), " in sent[-1][1]
