"""coach.steamlink: the drill server's game files from Steam's own CS2, on fake trees in a temp dir."""
from __future__ import annotations

import contextlib
import io
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import paths, serverdrills, steamlink as L, testserver

BIG = L.LINK_MIN
CS2 = L.BIN
PAK = "game/csgo/pak01_000.vpk"
OLD = "game/csgo/pak01_old.vpk"
GI = "game/csgo/gameinfo.gi"
CFG = "game/csgo/cfg/server.cfg"
HIS = ("game/csgo/cfg/autoexec.cfg", "game/csgo/shadercache/shaders.blob")  # in the game folder, in no depot
ACF = '"AppState"\n{\n\t"appid"\t\t"730"\n\t"StateFlags"\t\t"%s"\n\t"buildid"\t\t"%s"\n\t"InstalledDepots"\n\t{\n%s\t}\n}\n'
DEPOT = '\t\t"%s"\n\t\t{\n\t\t\t"manifest"\t\t"%s"\n\t\t\t"size"\t\t"8"\n\t\t}\n'


def varint(n: int) -> bytes:
    out = b""
    while n >= 0x80:
        out += bytes([n & 0x7F | 0x80])
        n >>= 7
    return out + bytes([n])


def field(num: int, value: int | bytes) -> bytes:
    if isinstance(value, int):
        return varint(num << 3) + varint(value)
    return varint(num << 3 | 2) + varint(len(value)) + value


def manifest(path: Path, files: dict[str, int], magic: int = L.PAYLOAD, extra: bytes = b"") -> None:
    """A depot manifest as Steam writes it: per file its name (Windows slashes), size, flags and hash;
    another section follows the list."""
    body = b"".join(field(1, field(1, name.replace("/", "\\").encode()) + field(2, 70000) + field(3, flags)
                             + field(5, b"\x01" * 20)) for name, flags in files.items()) + extra
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<II", magic, len(body)) + body + struct.pack("<II", 0x1F4812BE, 0))


class SteamLinkTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.steam = self.tmp / "steam"
        self.game = self.steam / "steamapps" / "common" / "Counter-Strike Global Offensive"
        self.home = self.tmp / "home"
        self.server = self.home / "cs2-server"
        for p in (mock.patch.object(paths, "STEAM_CANDIDATES", [self.steam]),
                  mock.patch.object(serverdrills, "server_home", lambda: self.home)):
            p.start()
            self.addCleanup(p.stop)
        self.said: list[str] = []
        self.install("100", {CS2: BIG, PAK: BIG + 1, OLD: BIG, GI: 40, CFG: 7})
        self.put(self.game / HIS[0], 9)
        self.put(self.game / HIS[1], BIG)

    def put(self, path: Path, size: int) -> None:
        """A new file (as Steam's update: never the old one written in place); big ones are sparse."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        with path.open("wb") as f:
            f.write(f"{path.name} {size}".encode())
            f.truncate(size)

    def install(self, build: str, files: dict[str, int], state: str = "4") -> None:
        """Steam's CS2 at `build`: its files, a depot for bin/ and one for the rest, the appmanifest."""
        for name, size in files.items():
            self.put(self.game / name, size)
        depots = {"1": {n: 0 for n in files if "/bin/" in n},
                  "2": {**{n: 0 for n in files if "/bin/" not in n}, "game/csgo/cfg": L.DIRECTORY}}
        for dep, names in depots.items():
            manifest(self.steam / "depotcache" / f"{dep}_{build}{dep}.manifest", names)
        self.acf = self.steam / "steamapps" / "appmanifest_730.acf"
        self.acf.write_text(ACF % (state, build, "".join(DEPOT % (dep, build + dep) for dep in depots)))

    def snap(self) -> dict[str, tuple]:
        """Each file of the game: its inode, mode, time, size and start. Links do not change these."""
        out = {}
        for p in sorted(self.game.rglob("*")):
            st = p.stat()
            out[str(p.relative_to(self.game))] = (st.st_ino, st.st_mode, st.st_mtime_ns, st.st_size,
                                                  p.read_bytes()[:64] if p.is_file() else b"")
        return out

    def link(self) -> int:
        return L.link(self.server, self.said.append)

    def test_link(self) -> None:
        before = self.snap()
        self.assertEqual(self.link(), 0)
        self.assertEqual(self.snap(), before)  # the game: every file as it was, nothing new in its folders
        for name in (CS2, PAK, OLD):
            self.assertTrue((self.server / name).samefile(self.game / name), name)
        for name in (GI, CFG):
            self.assertFalse((self.server / name).samefile(self.game / name), name)
            self.assertEqual((self.server / name).read_bytes(), (self.game / name).read_bytes())
            self.assertEqual((self.server / name).stat().st_nlink, 1)
        for name in HIS:
            self.assertFalse((self.server / name).exists(), name)
        self.assertEqual(L.mark(self.server), ["100", *sorted([CS2, PAK, OLD, GI, CFG])])
        self.assertEqual((self.server / L.ACF).read_text(), self.acf.read_text())
        self.assertEqual(self.said, ["CS2 server: Steam's own game files, build 100 (3 linked, 2 copied)"])
        self.assertEqual(list(self.tmp.rglob("*" + L.TMP)), [])
        self.assertEqual(testserver.stamp(), "100 100 - -")  # the test servers are made again from the linked one

        made = {p: p.stat().st_ino for p in self.server.rglob("*")}
        self.assertEqual(self.link(), 0)  # the same build: nothing to do
        self.assertEqual(self.said[-1], "CS2 server: Steam's own game files, build 100 (current)")
        self.assertEqual({p: p.stat().st_ino for p in self.server.rglob("*")}, made)
        self.assertEqual(self.snap(), before)

    def test_new_build(self) -> None:
        self.link()
        own = self.server / "game" / "csgo" / "addons" / "metamod.vdf"
        self.put(own, 5)                                   # the server's own: stays
        (self.server / GI).write_text("with Metamod")      # install.sh patched its copy
        (self.server / OLD).with_name("x" + L.TMP).touch()  # a run that was cut off
        (self.game / OLD).unlink()                         # Valve dropped this one
        self.install("200", {CS2: BIG, PAK: BIG + 2, GI: 40, CFG: 8})
        os.unlink(self.server / CFG)
        os.link(self.game / CFG, self.server / CFG)        # a small file that is a link becomes a copy
        before = self.snap()
        self.assertEqual(self.link(), 0)
        self.assertEqual(self.snap(), before)
        self.assertEqual(self.said[-1], "CS2 server: Steam's own game files, build 200 (2 linked, 2 copied)")
        for name in (CS2, PAK):
            self.assertTrue((self.server / name).samefile(self.game / name), name)
        for name in (GI, CFG):
            self.assertFalse((self.server / name).samefile(self.game / name), name)
            self.assertEqual((self.server / name).read_bytes(), (self.game / name).read_bytes())
        self.assertFalse((self.server / OLD).exists())
        self.assertTrue(own.exists())
        self.assertEqual(L.mark(self.server), ["200", *sorted([CS2, PAK, GI, CFG])])
        self.assertEqual(L.build((self.server / L.ACF).read_text()), "200")

    def test_nothing_to_link(self) -> None:
        def depot() -> Path:
            return self.steam / "depotcache" / "2_1002.manifest"

        cases = {  # what is wrong -> (the change, what link() says)
            "no Steam": (lambda: paths.STEAM_CANDIDATES.clear(), None),
            "no game binary": (lambda: (self.game / CS2).unlink(), None),
            "no appmanifest": (lambda: self.acf.unlink(), None),
            "no depot manifest": (lambda: depot().unlink(), "No such file"),
            "not a manifest": (lambda: manifest(depot(), {PAK: 0}, magic=7), "not a depot manifest"),
            "cut short": (lambda: depot().write_bytes(b"\xd0\x17"), "requires a buffer"),
            "a field it does not know": (lambda: manifest(depot(), {PAK: 0}, extra=varint(1 << 3 | 5) + b"1234"),
                                         "wire type 5"),
            "a file with no name": (lambda: manifest(depot(), {}, extra=field(1, field(2, 5))), "(1)"),
            "no depots": (lambda: self.acf.write_text(ACF % ("4", "100", "")), "no cs2 in the depots"),
        }
        for what, (change, says) in cases.items():
            with self.subTest(what):
                self.setUp()
                change()
                self.assertEqual(self.link(), L.NO_GAME)
                self.assertFalse((self.server / "game").exists())
                self.assertEqual(len(self.said), 1 if says else 0)
                self.assertIn(says or "", "".join(self.said))
        self.setUp()
        with mock.patch.object(L, "same_disk", lambda a, b: False):
            self.assertEqual(self.link(), L.NO_GAME)
        self.assertEqual(self.said, [f"Steam's CS2 is on another disk than {self.server}: no links"])
        self.assertFalse((self.server / "game").exists())
        self.assertTrue(L.same_disk(self.game, self.tmp))

    def test_steam_is_at_it(self) -> None:
        self.install("100", {CS2: BIG}, state="1026")
        self.assertEqual(self.link(), 1)  # no server yet: nothing to run, again later
        self.put(self.server / CS2, BIG)
        self.assertEqual(self.link(), 0)  # the server it has stays as it is
        self.assertFalse((self.server / CS2).samefile(self.game / CS2))
        self.assertEqual(L.mark(self.server), [])
        self.assertIsNone(L.build('"buildid" "100"'))

    def test_unlink(self) -> None:
        self.link()
        before = self.snap()
        self.assertEqual(L.unlink(self.server), 3)  # before steamcmd: no file of the game is in the folder
        self.assertEqual(self.snap(), before)
        left = sorted(str(p.relative_to(self.server)) for p in self.server.rglob("*") if p.is_file())
        self.assertEqual(left, sorted([GI, CFG]))

        self.put(self.server / L.ACF, 5)  # steamcmd's own folder: its manifest stays
        self.assertEqual(L.unlink(self.server), 0)
        self.assertTrue((self.server / L.ACF).exists())

        self.link()
        paths.STEAM_CANDIDATES.clear()    # the game is gone: its files are the server's now
        self.assertEqual(L.unlink(self.server), 0)
        self.assertTrue((self.server / PAK).exists())
        self.assertFalse((self.server / L.MARK).exists() or (self.server / L.ACF).exists())

    def test_main(self) -> None:
        def run(*argv: str) -> str:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(L.main(list(argv)), 0)
            return out.getvalue()

        self.assertEqual(run(str(self.server)), "  CS2 server: Steam's own game files, build 100 (3 linked, 2 copied)\n")
        self.assertEqual(run("--unlink", str(self.server)), f"  3 of Steam's game files taken out of {self.server}\n")
        self.assertEqual(run("--unlink", str(self.server)), "")


if __name__ == "__main__":
    unittest.main()
