"""coach.e2eslot: a bot e2e started by `uv run` in a build slot is refused, with the plain command."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import e2eslot

ROOT = Path(__file__).resolve().parent.parent
ARGV = ["python", "-u", "tools/peekserver/e2e.py", "--drill", "nades"]


class RefusedTest(unittest.TestCase):
    def refused(self, held: str | None, parent: str) -> tuple[int, list[str]]:
        said: list[str] = []
        env = {} if held is None else {e2eslot.HELD: held}
        with mock.patch.dict(os.environ, env), mock.patch.object(e2eslot, "parent", return_value=parent), \
                mock.patch.object(sys, "orig_argv", ARGV), mock.patch.object(sys, "executable", "/wt/.venv/bin/python"):
            if held is None:
                os.environ.pop(e2eslot.HELD, None)
            return e2eslot.refused(said.append), said

    def test_uv_run_in_a_build_slot_is_refused_with_the_same_command_plain(self) -> None:
        code, said = self.refused("1", "uv")
        self.assertEqual(code, 2)
        self.assertEqual(said[0].splitlines()[-1].strip(),
                         "/wt/.venv/bin/python -u tools/peekserver/e2e.py --drill nades")

    def test_a_ships_e2e_a_plain_one_and_uv_without_the_lock_run(self) -> None:
        for held, parent in [("1", "python"), ("1", "zsh"), (None, "uv"), ("0", "uv")]:
            self.assertEqual(self.refused(held, parent), (0, []), (held, parent))

    def test_the_parent_is_read_from_proc(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            at = Path(tmp) / str(os.getppid())
            self.assertEqual(e2eslot.parent(Path(tmp)), "")
            at.mkdir()
            (at / "comm").write_text("uv\n")
            self.assertEqual(e2eslot.parent(Path(tmp)), "uv")

    def test_every_script_that_starts_a_game_server_asks_first_and_none_documents_uv_run(self) -> None:
        for name in ("peekserver/e2e", "peekserver/e2e_client", "peekserver/nadecal", "ship", "shiptrain"):
            src = (ROOT / "tools" / f"{name}.py").read_text()
            self.assertIn("sys.exit(e2eslot.refused() or main(", src, name)
            self.assertNotIn("uv run python", src, name)


if __name__ == "__main__":
    unittest.main()
