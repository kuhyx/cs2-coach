"""A git worktree's data/ for the bot e2e: data/ is not in git, so a fresh worktree has none, and a
drill's SelfTest then stages its spots from what is left (the lineups drill: a book lineup, whose
throws land 94 u off by design, so every check that needs a landed throw fails; flashes -4's ship,
2026-12-19, and peeks 592's e2e failed so, with nothing wrong in their change). ensure() copies each
drill's data folder the worktree lacks from the main checkout (all of them under 1 MB), and the files a folder it
has lacks: a test once wrote data/trades/ with only the key cfg, so trades_de_dust2.json never came and both trade
e2e runs of wt-1797770943-3 failed before a rep (2026-12-22). A file the worktree has is never overwritten."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from coach.paths import ROOT

DIRS = ("dm", "nades", "peeks", "spray", "strafe", "timings", "trades", "util", "xhair")   # ROOT / "data" / <dir>: the drills' OUT


def _no_git_env() -> dict[str, str]:
    """The environment without GIT_DIR and the like (a git hook sets them): root's own repo, not the hook's."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def main_checkout(root: Path = ROOT) -> Path | None:
    """The checkout whose .git the worktree shares, None when root is that checkout or not in git."""
    try:
        common = subprocess.run(["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True, env=_no_git_env()).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    main = Path(common).parent
    return None if main.resolve() == root.resolve() else main


def _fill(src: Path, dst: Path) -> bool:
    """Copies the files of src dst lacks (subfolders too), none it has; whether it copied one."""
    copied = False
    for f in sorted(p for p in src.rglob("*") if p.is_file()):
        to = dst / f.relative_to(src)
        if to.exists():
            continue
        to.parent.mkdir(parents=True, exist_ok=True)
        tmp = to.with_name(f".{to.name}.{os.getpid()}.tmp")
        shutil.copy2(f, tmp)
        try:
            os.link(tmp, to)   # never over a file: e2e runs started together copy at once (ship.py, 2026-12-20)
            copied = True
        except FileExistsError:
            pass
        finally:
            tmp.unlink()
    return copied


def ensure(root: Path = ROOT, say=print) -> list[str]:
    """Copies the drill data folders, and their files, root/data lacks from the main checkout; the folders' names."""
    main = main_checkout(root)
    if main is None:
        return []
    copied = [d for d in DIRS if (main / "data" / d).is_dir() and _fill(main / "data" / d, root / "data" / d)]
    if copied:
        say(f"data/ from {main}: {', '.join(copied)} (what a worktree lacks of its own)")
    return copied
