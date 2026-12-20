"""tools/sizecheck.py: a changed text file over 15000 bytes fails the coverage run."""
from __future__ import annotations

import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location("sizecheck", REPO / "tools" / "sizecheck.py")
S = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(S)


class SizeCheckTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def put(self, name: str, data: bytes) -> None:
        (self.root / name).write_bytes(data)

    def test_over(self) -> None:
        self.put("ok.py", b"x" * S.LIMIT)
        self.put("big.py", b"x" * (S.LIMIT + 1))
        self.put("bigger.dart", b"y" * (S.LIMIT + 7))
        self.assertEqual(S.over(["ok.py", "big.py", "bigger.dart"], self.root), [("big.py", S.LIMIT + 1), ("bigger.dart", S.LIMIT + 7)])

    def test_skipped(self) -> None:
        self.put("big.png", b"\x89PNG\0" + b"x" * S.LIMIT)
        self.put("uv.lock", b"x" * S.LIMIT * 2)
        names = ["ALL", "", "gone.py", "big.png", "uv.lock"]
        self.assertEqual(S.over(names, self.root), [])

    def test_limit_is_repo_wide(self) -> None:
        self.assertEqual(S.over(["tools/sizecheck.py", "tests/test_sizecheck.py"]), [])

    def test_main(self) -> None:
        with mock.patch("sys.stdin", io.StringIO("tools/sizecheck.py\n")):
            self.assertEqual(S.main(), 0)
        self.put("big.py", b"x" * (S.LIMIT + 1))
        with mock.patch("sys.stdin", io.StringIO("big.py\n")), mock.patch.object(S, "over", return_value=[("big.py", 15001)]), \
                mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(S.main(), 1)
        self.assertIn("big.py: 15001 bytes, 1 over", err.getvalue())
