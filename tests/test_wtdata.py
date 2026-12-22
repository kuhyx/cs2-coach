from __future__ import annotations

import subprocess
from pathlib import Path
from unittest import mock

from coach import wtdata


def _git(*a: str, cwd: Path) -> None:
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, env=wtdata._no_git_env())


def _repo(tmp: Path) -> tuple[Path, Path]:
    main, wt = tmp / "main", tmp / "wt"
    main.mkdir()
    _git("init", "-q", cwd=main)
    _git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x", cwd=main)
    _git("worktree", "add", "-q", str(wt), cwd=main)
    return main, wt


def test_copies_what_the_worktree_lacks(tmp_path: Path) -> None:
    main, wt = _repo(tmp_path)
    (main / "data" / "nades").mkdir(parents=True)
    (main / "data" / "nades" / "nades_de_dust2.json").write_text("[1]")
    (main / "data" / "peeks").mkdir()
    (wt / "data" / "peeks").mkdir(parents=True)   # its own: kept
    said: list[str] = []
    assert wtdata.ensure(wt, said.append) == ["nades"]
    assert (wt / "data" / "nades" / "nades_de_dust2.json").read_text() == "[1]"
    assert said == [f"data/ from {main}: nades (what a worktree lacks of its own)"]
    assert wtdata.ensure(wt, said.append) == [] and len(said) == 1   # nothing left: nothing said


def test_fills_a_folder_that_lacks_files_and_keeps_its_own(tmp_path: Path) -> None:
    main, wt = _repo(tmp_path)   # wt-1797770943-3, 2026-12-22: data/trades/ with only the cfg
    src, dst = main / "data" / "trades", wt / "data" / "trades"
    (src / "sub").mkdir(parents=True)
    for name, text in (("cs2coach_tradedrill.cfg", "main"), ("trades_de_dust2.json", "[1]"), ("sub/x.json", "{}")):
        (src / name).write_text(text)
    dst.mkdir(parents=True)
    (dst / "cs2coach_tradedrill.cfg").write_text("edited")
    assert wtdata.ensure(wt, lambda _: None) == ["trades"]
    assert {p.relative_to(dst).as_posix(): p.read_text() for p in dst.rglob("*") if p.is_file()} == {
        "cs2coach_tradedrill.cfg": "edited", "trades_de_dust2.json": "[1]", "sub/x.json": "{}"}


def test_a_file_another_e2e_copied_meanwhile_is_kept(tmp_path: Path) -> None:
    main, wt = _repo(tmp_path)
    (main / "data" / "spray").mkdir(parents=True)
    (main / "data" / "spray" / "s.json").write_text("main")
    real = wtdata.os.link

    def racing(a, b):
        Path(b).write_text("theirs")   # another e2e made it after this one looked
        return real(a, b)
    with mock.patch.object(wtdata.os, "link", racing):
        assert wtdata.ensure(wt, lambda _: None) == []
    assert [p.name for p in (wt / "data" / "spray").iterdir()] == ["s.json"]   # no temp file left
    assert (wt / "data" / "spray" / "s.json").read_text() == "theirs"


def test_the_main_checkout_or_no_git_copies_nothing(tmp_path: Path) -> None:
    main, _ = _repo(tmp_path)
    (main / "data" / "nades").mkdir(parents=True)
    assert wtdata.main_checkout(main) is None and wtdata.ensure(main) == []
    plain = tmp_path / "plain"
    plain.mkdir()
    assert wtdata.main_checkout(plain) is None
    assert wtdata.main_checkout(tmp_path / "missing") is None   # git -C fails


def test_a_hooks_git_dir_is_not_followed(tmp_path: Path, monkeypatch) -> None:
    main, wt = _repo(tmp_path)
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "elsewhere" / ".git"))   # the commit hook's
    assert wtdata.main_checkout(wt) == main
