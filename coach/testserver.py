"""The bot e2e's own drill server, next to the live one (kuhy, 2026-12-17: "set it up so we
don't need to wait for the current session to end to run improvements").

tools/peekserver/e2e.py used to share the live server (cs2-server/): its session files, its
plugins (a test build hot-reloaded into his drill), its port and its unit. So it waited
for his session to end. It now plays on cs2-server-test/, a copy of the live tree:

    files of 1 MiB or more   hard links (the .vpk and .so files: 67 GB, no space, no time)
    the rest, and addons/    real copies (~300 MB: configs, Metamod, CounterStrikeSharp,
                             the plugins), so nothing the server writes reaches the live tree
    left out                 the drills' data folders, demos and logs (his, not the test's)

with its own port (PORT, GOTV TV_PORT) and unit (UNIT). The test's plugin build goes into
this tree only (install.sh with CS2COACH_SERVER_TREE=test), so his game never sees code
before it passed. sync() makes the copy again when the live server, Metamod or
CounterStrikeSharp changed (STAMP); the update unit waits for both servers (pgrep).
"""
from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

from coach import peekserver, serverdrills

TREE = "cs2-server-test"
INSTALL_TREE = "test"     # install.sh CS2COACH_SERVER_TREE: the plugins go to cs2-server-test/
PORT = 27125
TV_PORT = 27030
UNIT = "cs2-coach-peekserver-test.service"
STAMP = ".mirror"         # in the copy: what it was made from
LINK_MIN = 1 << 20        # bytes: bigger files are hard links


def live() -> Path:
    return serverdrills.server_home() / serverdrills.TREE


def root() -> Path:
    return serverdrills.server_home() / TREE


def stamp(src: Path | None = None) -> str:
    """The live server's build, Metamod and CounterStrikeSharp: the copy is current while
    this matches. The plugins are not in it: the test builds its own."""
    src = src or live()
    versions = serverdrills.server_home() / "versions"
    parts = [peekserver.buildid(src / "steamapps" / "appmanifest_730.acf") or "-"]
    for name in ("metamod", "css"):
        try:
            parts.append((versions / name).read_text().strip())
        except OSError:
            parts.append("-")
    return " ".join(parts)


def _data_dirs(src: Path) -> set[str]:
    """csgo/<plugin lowercased>/: each drill's session, results and clock (his)."""
    plugins = src / "game" / "csgo" / "addons" / "counterstrikesharp" / "plugins"
    return {p.name.lower() for p in plugins.iterdir() if p.is_dir()} if plugins.is_dir() else set()


def _skip(rel: Path, data: set[str]) -> bool:
    csgo = rel.parts[:2] == ("game", "csgo")
    if csgo and len(rel.parts) >= 3 and (rel.parts[2] in data or rel.parts[2] == "logs"):
        return True
    return rel.suffix in (".dem", ".log")


def _files(src: Path) -> Iterator[Path]:
    for d, dirs, files in os.walk(src):
        dirs.sort()
        for name in sorted(files) + [x for x in dirs if os.path.islink(os.path.join(d, x))]:
            yield Path(d, name).relative_to(src)


def copy(src: Path, dst: Path) -> None:
    """dst: src's tree, big files as hard links, the rest copied (module doc)."""
    data = _data_dirs(src)
    for rel in _files(src):
        if _skip(rel, data):
            continue
        s, t = src / rel, dst / rel
        t.parent.mkdir(parents=True, exist_ok=True)
        if s.is_symlink():
            t.symlink_to(os.readlink(s))
        elif s.stat().st_size >= LINK_MIN and "addons" not in rel.parts:
            os.link(s, t)
        else:
            shutil.copy2(s, t)


def current(dst: Path | None = None) -> bool:
    dst = dst or root()
    try:
        return (dst / STAMP).read_text() == stamp()
    except OSError:
        return False


def sync(say=print) -> bool:
    """Make the copy (again) if it is missing or older than the live server. False: no live
    server to copy (install.sh has not run)."""
    src, dst = live(), root()
    if not (src / "game" / "bin").is_dir():
        say(f"no live server in {src}: run tools/peekserver/install.sh first")
        return False
    if current(dst):
        return True
    say(f"test server: copying {src} to {dst} (big files as hard links)")
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    copy(src, tmp)
    (tmp / STAMP).write_text(stamp())
    shutil.rmtree(dst, ignore_errors=True)
    tmp.rename(dst)
    for f in (serverdrills.server_home() / "versions").glob(f"plugin-{INSTALL_TREE}-*"):
        f.unlink()  # the copy brought the live plugins: build the test's own again
    return True


def build(cmd: list[str], plugin: str, live: bool = False) -> bool:
    """Build `plugin` and install it: into the test tree (install.sh --plugin with
    CS2COACH_SERVER_TREE=test), or with `live` into his server (a running drill reloads it)."""
    env = os.environ | ({} if live else {"CS2COACH_SERVER_TREE": INSTALL_TREE})
    return subprocess.run([*cmd, str(peekserver.INSTALL), "--plugin", plugin], check=False, env=env).returncode == 0


def running() -> bool:
    return peekserver._active(UNIT)


def patches() -> list[tuple[object, str, object]]:
    """What the e2e swaps so the coach's server code drives the test server."""
    return [(serverdrills, "TREE", TREE), (peekserver, "PORT", PORT), (peekserver, "TV_PORT", TV_PORT),
            (peekserver, "UNIT", UNIT), (peekserver, "running", running)]
