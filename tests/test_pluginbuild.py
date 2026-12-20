"""coach.pluginbuild: the server's plugin is an old build (review 1797609176: no row had a "stage", the ladder
never ran and nothing said so). Also tradestage.no_ladder in the trade score."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest

from coach import history, pluginbuild, pluginready, serverdrills
from coach import tradedrill as T
from coach import tradestage as S
from coach.paths import ROOT


def tree(root: Path) -> Path:
    """A plugins/ tree: Foo with a .csproj linking Bar/Link.cs, its obj/ and bin/ left out."""
    for f, text in {"Foo/Foo.cs": "foo", "Foo/Foo.csproj": '<Compile Include="../Bar/Link.cs" /><Compile Include="../DrillCore/*.cs" />',
                    "Foo/Sub/More.cs": "more", "Foo/obj/Gen.cs": "gen", "Foo/bin/x.cs": "bin", "Foo/notes.txt": "x",
                    "DrillCore/Core.cs": "core", "Bar/Link.cs": "link", "Bar/Other.cs": "other"}.items():
        (root / "plugins" / f).parent.mkdir(parents=True, exist_ok=True)
        (root / "plugins" / f).write_text(text)
    return root


def test_sources_are_its_own_drillcore_and_linked_files(tmp_path: Path) -> None:
    root = tree(tmp_path)
    got = [f.relative_to(root / "plugins").as_posix() for f in pluginbuild.sources("Foo", root)]
    assert got == ["Bar/Link.cs", "DrillCore/Core.cs", "Foo/Foo.cs", "Foo/Foo.csproj", "Foo/Sub/More.cs"]


def test_source_id_follows_every_source(tmp_path: Path) -> None:
    root = tree(tmp_path)
    one = pluginbuild.source_id("Foo", root)
    assert len(one) == 12 and one == pluginbuild.source_id("Foo", root)
    (root / "plugins" / "Foo" / "obj" / "Gen.cs").write_text("other")
    assert pluginbuild.source_id("Foo", root) == one  # a build's output is no source
    for f in ("DrillCore/Core.cs", "Bar/Link.cs", "Foo/Sub/More.cs"):
        (root / "plugins" / f).write_text("changed " + f)
        assert pluginbuild.source_id("Foo", root) != one
        one = pluginbuild.source_id("Foo", root)


def test_the_trade_plugin_is_checked() -> None:
    assert "TradeDrill" in pluginbuild.CHECKED and serverdrills.DRILLS["trade"].plugin == "TradeDrill"
    names = {f.relative_to(ROOT / "plugins").as_posix() for f in pluginbuild.sources("TradeDrill")}
    assert {"TradeDrill/TradeDrill.Build.cs", "DrillCore/Drill.cs", "PeekReplay/FirstStop.cs"} <= names
    assert 'Include="DrillBuild" Value="$(DrillBuild)"' in (ROOT / "plugins/TradeDrill/TradeDrill.csproj").read_text()
    assert "ReadyRow();" in (ROOT / "plugins/TradeDrill/TradeDrill.cs").read_text()
    assert '-p:DrillBuild="$id"' in (ROOT / "tools/peekserver/install.sh").read_text()
    assert '> "$out/$name.build"' in (ROOT / "tools/peekserver/install.sh").read_text()  # coach.plugindeployed


def test_running_is_the_last_ready_row() -> None:
    assert pluginbuild.running([{"result": "traded"}]) is None
    assert pluginbuild.running([{"event": "ready", "build": "a"}, {"event": "ready", "build": "b"}]) == "b"  # a hot reload
    assert pluginbuild.running([{"event": "ready"}]) == ""  # a build from before the build id


def test_judge(tmp_path: Path) -> None:
    root = tree(tmp_path)
    want = pluginbuild.source_id("Foo", root)
    with mock.patch.object(pluginbuild, "CHECKED", ("Foo",)):
        for rows in ([], [{"event": "ready", "build": want}]):
            ev = {"verified": True}
            pluginbuild.judge("Foo", rows, ev, root)
            assert ev == {"verified": True}  # nothing loaded yet, or the current build
        assert pluginbuild.current("Foo", [{"event": "ready", "build": want}], root)
        for have in ("", "0123456789ab"):
            ev = {"verified": True, "why": "x"}
            pluginbuild.judge("Foo", [{"event": "ready", "build": have}], ev, root)
            assert ev == {"verified": False, "why": "stale_plugin",
                          "stale_plugin": {"plugin": "Foo", "running": have, "source": want}}
    ev = {"verified": True}
    pluginbuild.judge("Foo", [{"event": "ready", "build": ""}], ev, root)  # not a checked plugin
    assert ev == {"verified": True}


def test_warn_once() -> None:
    saved: list[dict] = []
    sent: list[tuple[str, str]] = []
    a = {"drill": "trade"}
    stale = {"stale_plugin": {"plugin": "TradeDrill", "running": "", "source": "abc"}}
    assert not pluginbuild.warn(a, {}, saved.append, lambda h, b: sent.append((h, b)))
    assert pluginbuild.warn(a, stale, saved.append, lambda h, b: sent.append((h, b)))
    assert not pluginbuild.warn(a, stale, saved.append, lambda h, b: sent.append((h, b)))  # once per session
    assert saved == [a] and a["stale_plugin_t"] and len(sent) == 1
    assert sent[0][0].startswith("OLD PLUGIN: TradeDrill") and "(none)" in sent[0][1] and "abc" in sent[0][1]


def test_pluginready_warn_says_old_plugin() -> None:
    a = {"drill": "trade"}
    with mock.patch.object(pluginready, "_send") as send:
        assert pluginready.warn(a, {"stale_plugin": {"plugin": "TradeDrill", "running": "x", "source": "y"}}, lambda a: None)
    assert send.call_args.args[0].startswith("OLD PLUGIN")


def test_main_prints_the_id(capsys: pytest.CaptureFixture[str]) -> None:
    pluginbuild.main(["TradeDrill"])
    assert capsys.readouterr().out.strip() == pluginbuild.source_id("TradeDrill")


def test_server_evidence_of_an_old_build(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(serverdrills, "folder", lambda drill: tmp_path)
    rep = {"t": 1.0, "session": "s1", "spot": 1, "result": "traded", "traded": True, "secs": 1.0, "stage": 0}
    base = {"shots": 5, "need_shots": 0, "seen_map": True, "ok_time": True, "ok_shots": True, "active_min": 1, "inputs": True}
    for build, stale in ((pluginbuild.source_id("TradeDrill"), False), ("old", True)):
        (tmp_path / "results.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in ({"t": 0.5, "session": "s1", "event": "ready", "build": build}, rep)))
        ev = dict(base)
        serverdrills.evidence("trade", ev, "s1", [], "traded_pct")
        assert ev["verified"] is not stale and ("stale_plugin" in ev) is stale and ev["log_lines"] == 1


def test_history_records_stale_plugin(tmp_path: Path) -> None:
    act = tmp_path / "active.json"
    off = {"seen_map": True, "verified": False, "countable": True, "active_min": 2,
           "why": "stale_plugin", "stale_plugin": {"plugin": "TradeDrill", "running": "", "source": "abc"}}
    for why, ev, want in (("dropped", off, "stale_plugin"), ("partial", off, "stale_plugin"),
                          ("dropped", {k: v for k, v in off.items() if k != "stale_plugin"}, "dropped"),
                          ("logged", off | {"verified": True}, "logged")):
        act.write_text(json.dumps({"drill": "trade", "date": "2026-12-18", "started": 1.0, "server": None}))
        row = history.record(act, why, lambda a, ev=ev: ev)  # type: ignore[misc]
        assert row is not None and row["why"] == want
    assert history.load()[0]["evidence"]["stale_plugin"]["source"] == "abc"


def test_no_ladder() -> None:
    old = [{"t": 1.0, "spot": 9, "result": "traded", "traded": True, "secs": 1.0}] * 2
    assert S.no_ladder(old) and not S.no_ladder([]) and not S.no_ladder(old + [old[0] | {"stage": 0}])
    g = T.score(old)
    assert g["no_ladder"] is True and g["full_reps"] == 2  # flagged; the reps ran at full speed, as counted
    assert T.score(old + [old[0] | {"stage": 1}])["no_ladder"] is False


def test_the_self_test_checks_the_build() -> None:
    rows = [{"event": "ready", "build": pluginbuild.source_id("TradeDrill")}]
    assert dict(T.test_checks(rows))[T.BUILD] and not dict(T.test_checks([{"event": "ready", "build": ""}]))[T.BUILD]
