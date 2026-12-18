"""Locate Steam, CS2 and the logged-in account. No hardcoded install paths."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMOS = ROOT / "demos"
MATCHES = ROOT / "reports" / "matches"
REPORTS = ROOT / "reports"


def main_root(root: Path = ROOT) -> Path:
    """kuhy's checkout, where data/ lives: `root` itself, or for a linked worktree (its .git a file,
    "gitdir: <main>/.git/worktrees/<name>") <main>. The ideas task's agents work in worktrees with no data/."""
    try:
        line = (root / ".git").read_text()
    except OSError:  # a directory: the main checkout
        return root
    gitdir = Path(line.removeprefix("gitdir:").strip())
    return gitdir.parents[2] if gitdir.parent.name == "worktrees" and gitdir.parents[1].name == ".git" else root


STEAM_CANDIDATES = [
    Path.home() / ".local/share/Steam",
    Path.home() / ".steam/steam",
    Path.home() / ".var/app/com.valvesoftware.Steam/.local/share/Steam",
]


def steam_root() -> Path | None:
    for c in STEAM_CANDIDATES:
        if (c / "steamapps").is_dir() or (c / "config").is_dir():
            return c.resolve()
    return None


def library_folders() -> list[Path]:
    root = steam_root()
    if not root:
        return []
    libs = [root]
    vdf = root / "steamapps" / "libraryfolders.vdf"
    if vdf.exists():
        for m in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text(errors="replace")):
            p = Path(m.group(1))
            if p not in libs:
                libs.append(p)
    return libs


def cs2_dir() -> Path | None:
    for lib in library_folders():
        d = lib / "steamapps" / "common" / "Counter-Strike Global Offensive"
        if (d / "game" / "csgo").is_dir():
            return d
    return None


def videos_dir() -> Path:
    """Session videos: <XDG videos folder>/cs2. home-tidy sweeps any other ~ entry to ~/inbox
    (~/Videos went there mid-match on 2026-12-15), so not a fixed ~/Videos."""
    home = Path.home()
    base = home / "Videos"
    f = home / ".config" / "user-dirs.dirs"
    if f.exists():
        m = re.search(r'^XDG_VIDEOS_DIR="([^"]+)"', f.read_text(errors="replace"), re.M)
        if m:
            base = Path(m.group(1).replace("$HOME", str(home)))
    return base / "cs2"


def steamid64() -> str | None:
    """SteamID64 of the most recent Steam login (from loginusers.vdf)."""
    root = steam_root()
    if not root:
        return None
    f = root / "config" / "loginusers.vdf"
    if not f.exists():
        return None
    text = f.read_text(errors="replace")
    blocks = re.findall(r'"(7656\d{13})"\s*\{([^}]*)\}', text)
    for sid, body in blocks:
        if re.search(r'"MostRecent"\s+"1"', body):
            return sid
    return blocks[0][0] if blocks else None
