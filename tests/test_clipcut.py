"""coach.clipcut (the parallel cut) and coach.clipuser (his userdata put back)."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from coach import clipcut, clipuser, cs2procs


def test_cut_cmd_slows_the_window_back_to_real_time(tmp_path: Path) -> None:
    cmd = clipcut.cut_cmd(tmp_path / "s.mkv", 12.3456, tmp_path / "c.mkv.part")
    assert cmd[:3] == ["nice", "-n", "19"] and cmd[cmd.index("-ss") + 1] == "12.346"
    assert cmd[cmd.index("-t") + 1] == "1.000" and cmd[cmd.index("-vf") + 1] == "setpts=8*PTS"
    assert cmd[cmd.index("-r") + 1] == "30" and cmd[-1] == str(tmp_path / "c.mkv.part")
    assert clipcut.RATE == clipcut.SPEED * 30 and clipcut.CLIP == 8


def test_cut_all_runs_a_chunk_at_once_and_keeps_only_what_came_out(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(clipcut.os, "cpu_count", lambda: 2)
    log = []

    def popen(cmd, **kw):
        out = Path(cmd[-1])
        log.append(("start", out.name))
        if "c3" not in out.name:
            out.write_bytes(b"" if "c2" in out.name else b"clip")  # c2 is empty, c3 never written
        return NS(wait=lambda: log.append(("wait", out.name)) or (1 if "c4" in out.name else 0))

    jobs = [(i * 2.0, tmp_path / "m" / f"c{i}.mkv") for i in range(5)]
    done = clipcut.cut_all(popen, tmp_path / "s.mkv", jobs)
    assert [d.name for d in done] == ["c0.mkv", "c1.mkv"]
    assert [k for k, _ in log] == ["start", "start", "wait", "wait"] * 2 + ["start", "wait"]  # 2 at a time
    assert sorted(p.name for p in (tmp_path / "m").iterdir()) == ["c0.mkv", "c1.mkv"]  # no .part left
    assert clipcut.cut_all(popen, tmp_path / "s.mkv", []) == []


@pytest.fixture
def steam(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(clipuser, "steamid64", lambda: "76561198009649542")
    monkeypatch.setattr(clipuser, "steam_root", lambda: tmp_path / "steam")
    return tmp_path / "steam" / "userdata" / "49383814" / "730"


def test_snapshot_restore(steam: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (steam / "local" / "cfg").mkdir(parents=True)
    (steam / "remote").mkdir()
    (steam / "local" / "cfg" / "a.vcfg").write_text("one")
    (steam / "local" / "cfg" / "dir").mkdir()
    (steam / "remote" / "b.vcfg").write_text("two")
    snap = clipuser.snapshot()
    assert sorted(f.name for f in snap) == ["a.vcfg", "b.vcfg"]
    (steam / "local" / "cfg" / "a.vcfg").write_text("changed")
    (steam / "remote" / "b.vcfg").unlink()
    his = ["5"]
    monkeypatch.setattr(cs2procs, "his", lambda: his)
    clipuser.restore(snap)  # his CS2 runs: not touched
    assert (steam / "local" / "cfg" / "a.vcfg").read_text() == "changed"
    his.clear()
    clipuser.restore(snap)
    assert (steam / "local" / "cfg" / "a.vcfg").read_text() == "one" and (steam / "remote" / "b.vcfg").read_text() == "two"
    clipuser.restore(snap)  # nothing changed: nothing written
    assert clipuser.snapshot().keys() == snap.keys()


def test_snapshot_without_steam(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(clipuser, "steamid64", lambda: None)
    assert clipuser.snapshot() == {}
