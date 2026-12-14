"""Workshop map names from downloaded items (single .vpk and split packages)."""
from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

from coach import cs2ctl


def _vpk_dir(files: list[tuple[str, str, str]]) -> bytes:
    """A minimal VPK v2 directory listing `files` as (extension, folder, name)."""
    tree = b""
    by_ext: dict[str, dict[str, list[str]]] = {}
    for ext, folder, name in files:
        by_ext.setdefault(ext, {}).setdefault(folder, []).append(name)
    for ext, folders in by_ext.items():
        tree += ext.encode() + b"\0"
        for folder, names in folders.items():
            tree += folder.encode() + b"\0"
            for n in names:
                tree += n.encode() + b"\0" + struct.pack("<IHHIIH", 0, 0, 0, 0, 0, 0xFFFF)
            tree += b"\0"
        tree += b"\0"
    tree += b"\0"
    return struct.pack("<IIIIIII", 0x55AA1234, 2, len(tree), 0, 0, 0, 0) + tree


class WorkshopMapTest(unittest.TestCase):
    def setUp(self) -> None:
        self.d = Path(tempfile.mkdtemp())

    def test_split_package_reads_the_nested_map(self) -> None:
        (self.d / "3070244462_000.vpk").write_bytes(b"x")
        (self.d / "3070244462_dir.vpk").write_bytes(_vpk_dir([
            ("vtex_c", "materials", "wall"),
            ("vpk", "maps", "aim_botz_3dsky"),
            ("vpk", "maps", "aim_botz"),
            ("txt", "maps", "aim_botz"),
        ]))
        self.assertEqual(cs2ctl.vpk_map_name(self.d, 3070244462), "aim_botz")

    def test_single_vpk_is_the_map(self) -> None:
        (self.d / "recoil_master.vpk").write_bytes(b"x")
        self.assertEqual(cs2ctl.vpk_map_name(self.d, 3100869952), "recoil_master")

    def test_split_package_without_a_map_is_unknown(self) -> None:
        (self.d / "1_000.vpk").write_bytes(b"x")
        (self.d / "1_dir.vpk").write_bytes(b"not a vpk")
        self.assertIsNone(cs2ctl.vpk_map_name(self.d, 1))

    def test_not_downloaded(self) -> None:
        self.assertIsNone(cs2ctl.vpk_map_name(self.d / "missing", 1))


if __name__ == "__main__":
    unittest.main()
