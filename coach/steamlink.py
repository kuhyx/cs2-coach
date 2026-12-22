"""The drill server's game files from Steam's own CS2, on a PC that has the game (kuhy, 2026-12-22: "A").

steamcmd gives the server a second copy of the game: 71 GB. With the game on the same disk the
server takes Steam's files instead (tools/peekserver/install.sh, before steamcmd):

    files of 1 MiB or more   hard links (760 files, 71.1 GB: no space, no download)
    the rest                 real copies (2369 files, 52 MB: the cfgs, and gameinfo.gi, which
                             install.sh patches for Metamod)

Only the files Valve ships: the list comes from Steam's depot manifests (depotcache/), so his cfgs,
logs, replays and shader cache in the game folder never reach the server. Nothing of the game is
ever opened for writing, and its mode, owner and times stay: a link or a copy is made under a
temporary name and renamed into place. The server does not write to a file it shares either (the
test servers are link copies since 2026-12-17; byte compare of all 3130 files, 2026-12-22).

MARK in the server folder holds the build and the files taken; a new build of the game (Steam
replaces what changed) takes them again and drops the ones Valve dropped. Before steamcmd works
on a folder, unlink() takes every file of the game out of it: steamcmd may patch a file in place.
"""
from __future__ import annotations

import os
import re
import shutil
import struct
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

from coach.paths import cs2_dir, steam_root

LINK_MIN = 1 << 20     # bytes, as coach.testserver: bigger files are hard links
MARK = ".steamlink"    # in the server folder: the game's build, then each file taken from it
TMP = ".steamlink~"    # a link or copy before its rename
ACF = "steamapps/appmanifest_730.acf"  # the server's manifest (coach.peekserver.current reads its build)
BIN = "game/bin/linuxsteamrt64/cs2"
PAYLOAD = 0x71F617D0   # a depot manifest starts with this, a length and the file list (protobuf)
DIRECTORY = 64         # a listed file's flag
NO_GAME = 3            # exit code: no game to link here, install.sh takes steamcmd


def _varint(b: bytes, i: int) -> tuple[int, int]:
    n = shift = 0
    while True:
        n |= (b[i] & 0x7F) << shift
        shift += 7
        i += 1
        if b[i - 1] < 0x80:
            return n, i


def _fields(b: bytes) -> Iterator[tuple[int, int | bytes]]:
    """(number, value) of each field of a protobuf message; the file list has varints and bytes only."""
    i = 0
    while i < len(b):
        key, i = _varint(b, i)
        if key & 7 == 0:
            value, i = _varint(b, i)
            yield key >> 3, value
        elif key & 7 == 2:
            n, i = _varint(b, i)
            yield key >> 3, b[i:i + n]
            i += n
        else:
            raise ValueError(f"wire type {key & 7}")


def depot(manifest: Path) -> set[str]:
    """The files of one depot manifest (field 1: a file, with 1 its name, 3 its flags)."""
    b = manifest.read_bytes()
    magic, n = struct.unpack_from("<II", b)
    if magic != PAYLOAD:
        raise ValueError(f"{manifest.name}: not a depot manifest")
    files = (dict(_fields(m)) for num, m in _fields(b[8:8 + n]) if num == 1)
    return {f[1].decode().replace("\\", "/") for f in files if not f.get(3, 0) & DIRECTORY}


def listed(acf: str, depotcache: Path) -> list[str]:
    """Every file of the installed game: the depots of its appmanifest, each with its manifest."""
    names: set[str] = set()
    for dep, manifest in re.findall(r'"(\d+)"\s*\{\s*"manifest"\s+"(\d+)"', acf):
        names |= depot(depotcache / f"{dep}_{manifest}.manifest")
    if BIN not in names:
        raise ValueError("no cs2 in the depots")
    return sorted(names)


def build(acf: str) -> str | None:
    """The game's build once Steam is done with it (StateFlags 4: no install or update on)."""
    state = re.search(r'"StateFlags"\s+"(\d+)"', acf)
    found = re.search(r'"buildid"\s+"(\d+)"', acf)
    return found.group(1) if found and state and state.group(1) == "4" else None


def mark(server: Path) -> list[str]:
    """MARK's lines: the build, then the files; [] for a folder that is not linked."""
    try:
        return (server / MARK).read_text().splitlines()
    except OSError:
        return []


def _put(text: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + TMP)
    tmp.write_text(text)
    os.replace(tmp, path)


def sync(game: Path, server: Path, names: list[str]) -> tuple[int, int]:
    """Each of `names` in `server` is the game's: the same file (big) or a copy with its size and
    time (small, and never a link: the server may write it). (linked, copied) now."""
    linked = copied = 0
    for name in names:
        s, t = game / name, server / name
        want = s.stat()
        big = want.st_size >= LINK_MIN
        try:
            have = t.stat()
        except FileNotFoundError:
            have = None
        if have and (os.path.samestat(have, want) if big else have.st_nlink == 1
                     and (have.st_size, have.st_mtime_ns) == (want.st_size, want.st_mtime_ns)):
            continue
        t.parent.mkdir(parents=True, exist_ok=True)
        tmp = t.with_name(t.name + TMP)
        tmp.unlink(missing_ok=True)
        if big:
            os.link(s, tmp)
        else:
            shutil.copy2(s, tmp)
        os.replace(tmp, t)
        linked += big
        copied += not big
    return linked, copied


def same_disk(a: Path, b: Path) -> bool:
    return a.stat().st_dev == b.stat().st_dev


def link(server: Path, say: Callable[[str], None] = print) -> int:
    """`server` holds Steam's CS2 at its build. 0: it does; NO_GAME: nothing to link here (no game,
    another disk, no file list); 1: Steam is still at it and there is no server yet."""
    game, steam = cs2_dir(), steam_root()
    if not game or not steam or not (game / BIN).is_file():
        return NO_GAME
    server.mkdir(parents=True, exist_ok=True)
    try:
        acf = (game.parent.parent / Path(ACF).name).read_text(errors="replace")
    except OSError:
        return NO_GAME
    if not same_disk(game, server):
        say(f"Steam's CS2 is on another disk than {server}: no links")
        return NO_GAME
    at = build(acf)
    old = mark(server)
    if not at:
        say("Steam is installing or updating CS2: the server takes its files once that is done")
        return 0 if (server / BIN).is_file() else 1
    if old[:1] == [at] and (server / BIN).is_file():
        say(f"CS2 server: Steam's own game files, build {at} (current)")
        return 0
    try:
        names = listed(acf, steam / "depotcache")
    except (OSError, ValueError, LookupError, struct.error) as e:
        say(f"Steam's file list of CS2 is not readable ({e}): no links")
        return NO_GAME
    linked, copied = sync(game, server, names)
    for name in set(old[1:]) - set(names):
        (server / name).unlink(missing_ok=True)
    _put(acf, server / ACF)
    _put("\n".join([at, *names]) + "\n", server / MARK)
    say(f"CS2 server: Steam's own game files, build {at} ({linked} linked, {copied} copied)")
    return 0


def unlink(server: Path) -> int:
    """No file in `server` is a file of the game any more (the count taken out). A folder that was
    linked loses MARK and its manifest too, so steamcmd checks every file and fetches those."""
    game, n = cs2_dir(), 0
    for folder, _, files in os.walk(server) if game else ():
        for name in files:
            t = Path(folder, name)
            s = game / t.relative_to(server)
            if s.is_file() and t.is_file() and t.samefile(s):
                t.unlink()
                n += 1
    if n or mark(server):
        (server / ACF).unlink(missing_ok=True)
        (server / MARK).unlink(missing_ok=True)
    return n


def main(argv: list[str]) -> int:
    if argv[0] == "--unlink":
        n = unlink(Path(argv[1]))
        if n:
            print(f"  {n} of Steam's game files taken out of {argv[1]}")
        return 0
    return link(Path(argv[0]), lambda line: print(f"  {line}"))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
