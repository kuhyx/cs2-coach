"""A git worktree's data/ for the bot e2e: data/ is not in git, so a fresh worktree has none, and a
drill's SelfTest then stages its spots from what is left (the lineups drill: a book lineup, whose
throws land 94 u off by design, so every check that needs a landed throw fails; flashes -4's ship,
2026-12-19, and peeks 592's e2e failed so, with nothing wrong in their change). ensure() copies each
drill's data folder the worktree lacks from the main checkout (all of them under 1 MB)."""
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


def ensure(root: Path = ROOT, say=print) -> list[str]:
    """Copies the drill data folders root/data lacks from the main checkout; their names."""
    main = main_checkout(root)
    if main is None:
        return []
    copied = [d for d in DIRS if not (root / "data" / d).exists() and (main / "data" / d).is_dir()]
    for d in copied:
        # dirs_exist_ok: e2e runs started together copy at once (ship.py, 2026-12-20: 5 of 9 died on FileExistsError)
        shutil.copytree(main / "data" / d, root / "data" / d, dirs_exist_ok=True)
    if copied:
        say(f"data/ from {main}: {', '.join(copied)} (a worktree has none of its own)")
    return copied
