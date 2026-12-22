"""tools/app_coverage.sh: what flutter gets from the commit hook's environment."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


class AppCoverageTest(unittest.TestCase):
    def test_flutter_gets_no_git_index_and_no_screen(self) -> None:
        """git commit's GIT_INDEX_FILE reached pub's git checkout, which filled the commit's index with another repo."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for sub in ("tools", "app/lib", "app/coverage", "bin"):
                (root / sub).mkdir(parents=True)
            shutil.copy(REPO / "tools" / "app_coverage.sh", root / "tools")
            (root / "app/lib/a.dart").write_text("")
            (root / "app/coverage/lcov.info").write_text("SF:lib/a.dart\nDA:1,1\n")
            (root / "bin/flutter").write_text(f"#!/bin/sh\nenv > {root}/env\n")
            (root / "bin/flutter").chmod(0o755)
            env = os.environ | {"PATH": f"{root}/bin:{os.environ['PATH']}", "GIT_INDEX_FILE": f"{root}/index",
                                "GIT_DIR": f"{root}/git", "DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-0"}
            r = subprocess.run(["bash", str(root / "tools/app_coverage.sh")], env=env, capture_output=True, text=True,
                               check=False)
            self.assertEqual((r.returncode, r.stdout), (0, "app coverage: 100 % of 1 lines\n"), r.stderr)
            got = {line.split("=", 1)[0] for line in (root / "env").read_text().splitlines()}
        self.assertEqual(got & {"GIT_INDEX_FILE", "GIT_DIR", "DISPLAY", "WAYLAND_DISPLAY"}, set())


if __name__ == "__main__":
    unittest.main()
