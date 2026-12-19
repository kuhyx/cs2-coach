"""coach.clipcut (the parallel cut) and coach.clipuser (his userdata put back)."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from coach import clipcut, clipuser, cs2procs


def test_cut_cmd_slows_the_window_back_to_real_time(tmp_path: Path) -> None:
    cmd = clipcut.cut_cmd(tmp_path / "s.mkv", 12.3456, tmp_path / "c.mkv.part")
    assert cmd[:3] == ["nice", "-n", "19"] and cmd[cmd.index("-ss") + 1] == "12.346"
    assert cmd[cmd.index("-t") + 1] == f"{8 / clipcut.SPEED:.3f}"
    assert cmd[cmd.index("-vf") + 1] == f"setpts={clipcut.SPEED}*PTS"
    assert cmd[cmd.index("-r") + 1] == "30" and cmd[-1] == str(tmp_path / "c.mkv.part")
    slow = clipcut.cut_cmd(tmp_path / "s.mkv", 1.0, tmp_path / "c.mkv.part", 2)
    assert slow[slow.index("-t") + 1] == "4.000" and slow[slow.index("-vf") + 1] == "setpts=2*PTS"
    assert clipcut.rate(4) == 120 and clipcut.rate(2) == 60 and clipcut.CLIP == 8 and clipcut.SPEED == clipcut.LADDER[0]
    assert clipcut.LADDER[-1] == 1 and list(clipcut.LADDER) == sorted(clipcut.LADDER, reverse=True)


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


def counter(counts: dict[str, bytes], cmds: list | None = None):
    def popen(cmd, **kw):
        if cmds is not None:
            cmds.append(cmd)
        return NS(communicate=lambda: (None, counts.get(Path(cmd[cmd.index("-i") + 1]).name)))
    return popen


def test_distinct_counts_the_last_frame_line_of_each_clip(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(clipcut.os, "cpu_count", lambda: 2)
    cmds: list = []
    popen = counter({"a.mkv": b"frame=   10 fps=1\nframe=  233 fps=9 q=-0\n", "b.mkv": b"nothing", "c.mkv": None}, cmds)
    clips = [tmp_path / n for n in ("a.mkv", "b.mkv", "c.mkv")]
    assert clipcut.distinct_all(popen, clips) == {clips[0]: 233, clips[1]: 0, clips[2]: 0}
    assert cmds[0][:3] == ["nice", "-n", "19"] and "mpdecimate=hi=200:lo=100:frac=0.1" in cmds[0]
    assert clipcut.distinct_all(popen, []) == {}


def cutter(counts: dict[str, bytes]):
    def popen(cmd, **kw):
        if "-ss" in cmd:
            Path(cmd[-1]).write_bytes(b"clip")
            return NS(wait=lambda: 0)
        return counter(counts)(cmd)
    return popen


def test_finish_cuts_removes_the_session_and_drops_the_jumpy_for_a_slower_pass(tmp_path: Path) -> None:
    sess = tmp_path / "s.mkv"
    sess.write_bytes(b"s")
    popen = cutter({"good.mkv.take": b"frame=228", "bad.mkv.take": b"frame=227"})
    jobs = [(0.0, tmp_path / "m" / "good.mkv"), (9.0, tmp_path / "m" / "bad.mkv")]
    good, rough = clipcut.finish(popen, sess, jobs, 2)
    assert [g.name for g in good] == ["good.mkv"] and [r.name for r in rough] == ["bad.mkv"]
    assert not sess.exists() and [f.name for f in (tmp_path / "m").iterdir()] == ["good.mkv"]


def test_at_the_last_speed_the_best_rough_take_stays_marked_and_never_replaces_a_better_one(tmp_path: Path) -> None:
    m, clip = tmp_path / "m", tmp_path / "m" / "c.mkv"
    last = clipcut.LADDER[-1]

    def finish(n: int, speed: int = last) -> tuple[list[Path], list[Path]]:
        (tmp_path / "s.mkv").write_bytes(b"s")
        return clipcut.finish(cutter({"c.mkv.take": b"frame=%d" % n}), tmp_path / "s.mkv", [(0.0, clip)], speed)

    assert finish(100, last + 1) == ([], [clip]) and not clip.exists()  # not the last speed: nothing kept
    assert finish(100) == ([], [clip]) and clip.exists() and (m / "c.rough").read_text() == "100"
    clip.write_bytes(b"better")
    assert finish(90) == ([], [clip]) and clip.read_bytes() == b"better" and (m / "c.rough").read_text() == "100"
    assert finish(150) == ([], [clip]) and clip.read_bytes() == b"clip" and (m / "c.rough").read_text() == "150"
    clip.write_bytes(b"smooth")
    (m / "c.rough").unlink()
    assert finish(200) == ([], [clip]) and clip.read_bytes() == b"smooth" and not (m / "c.rough").exists()  # no mark: smooth
    (m / "c.rough").write_text("150")
    assert finish(240) == ([clip], []) and clip.read_bytes() == b"clip" and not (m / "c.rough").exists()
    assert sorted(f.name for f in m.iterdir()) == ["c.mkv"]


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
