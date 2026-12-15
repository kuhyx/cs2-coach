"""coach.paths.videos_dir: session videos in the XDG videos folder (home-tidy sweeps ~/Videos)."""
from __future__ import annotations

from pathlib import Path

from coach import paths


def _home(monkeypatch, tmp_path: Path, dirs: str | None) -> Path:
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    if dirs is not None:
        (tmp_path / ".config").mkdir()
        (tmp_path / ".config" / "user-dirs.dirs").write_text(dirs)
    return tmp_path


def test_xdg_videos_dir(monkeypatch, tmp_path: Path) -> None:
    home = _home(monkeypatch, tmp_path, '# x\nXDG_MUSIC_DIR="$HOME/m"\nXDG_VIDEOS_DIR="$HOME/media/videos"\n')
    assert paths.videos_dir() == home / "media" / "videos" / "cs2"


def test_no_videos_entry(monkeypatch, tmp_path: Path) -> None:
    home = _home(monkeypatch, tmp_path, 'XDG_MUSIC_DIR="$HOME/m"\n')
    assert paths.videos_dir() == home / "Videos" / "cs2"


def test_no_user_dirs(monkeypatch, tmp_path: Path) -> None:
    home = _home(monkeypatch, tmp_path, None)
    assert paths.videos_dir() == home / "Videos" / "cs2"
