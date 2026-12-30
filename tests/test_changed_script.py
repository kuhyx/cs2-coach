"""scripts/test_changed.sh: a hook's seconds go to the change's own tests (2026-12-28: the whole app suite ran
first, 25 s of a hook's 6 s, so commits passed with "NO test finished"). The lock's tests run in the lock's own .venv
(2026-12-30: in the coach's they had no "freedays", and a commit that touched them failed)."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


class ChangedScriptTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.bin = Path(tmp.name) / "bin"
        self.bin.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GATE_", "TEST_CHANGED"))}
        self.env |= {"PATH": f"{self.bin}:{os.environ['PATH']}"}
        for f in ("uv.lock", "app/test/a_test.dart", "app/lib/a.dart", "app/lib/b.dart", "app/lib/d.dart", "tests/test_x.py"):
            self.write(f, "")
        self.write("app/test/c_test.dart", "import 'package:cs2_coach/b.dart';\n")
        self.write("scripts/x", "")
        shutil.copy(REPO / "scripts/test_changed.sh", self.root / "scripts")
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", "commit", "-qm", "x")

    def git(self, *a: str) -> None:
        subprocess.run(["git", *a], cwd=self.root, env=self.env, check=True, capture_output=True)

    def write(self, f: str, text: str = "changed\n") -> None:
        (self.root / f).parent.mkdir(parents=True, exist_ok=True)
        (self.root / f).write_text(text)

    def run_it(self, *changed: str, app: int = 0, py: int = 0) -> tuple[int, str, str]:
        """(exit code, flutter's arguments, pytest's) with stubs that end with `app` and `py`."""
        for name, rc in (("flutter", app), ("uv", py)):
            stub = self.bin / name
            stub.write_text(f'#!/bin/sh\necho "$@" > {self.bin}/{name}.args\nexit {rc}\n')
            stub.chmod(0o755)
        for f in changed:
            self.write(f)
        r = subprocess.run(["bash", "scripts/test_changed.sh"], cwd=self.root, env=self.env, capture_output=True,
                           text=True, check=False)
        args = [p.read_text().strip() if (p := self.bin / f"{n}.args").exists() else "" for n in ("flutter", "uv")]
        return r.returncode, args[0], args[1]

    def test_only_the_changes_own_tests_on_both_sides(self) -> None:
        rc, app, py = self.run_it("app/lib/a.dart", "tests/test_x.py")
        self.assertEqual((rc, app, py), (0, "test --reporter=failures-only test/a_test.dart",
                                         "run pytest -q --tb=short tests/test_x.py"))

    def test_no_test_of_its_name_runs_those_that_import_it(self) -> None:
        self.assertEqual(self.run_it("app/lib/b.dart"), (0, "test --reporter=failures-only test/c_test.dart", ""))

    def test_nothing_reaches_it_runs_the_whole_app_suite(self) -> None:
        self.assertEqual(self.run_it("app/lib/a.dart", "app/lib/d.dart"), (0, "test --reporter=failures-only", ""))

    def test_a_failure_on_either_side_fails(self) -> None:
        self.assertEqual(self.run_it("app/lib/a.dart", "tests/test_x.py", app=1)[0], 1)
        self.assertEqual(self.run_it("app/lib/a.dart", "tests/test_x.py", py=3)[0], 3)
        self.assertEqual(self.run_it("app/lib/a.dart", app=1)[0], 1)

    def lock_python(self, rc: int = 0) -> None:
        """A lock .venv whose python writes its arguments down and ends with `rc`."""
        for f, does in ((self.root / "guard/.venv/bin/python", f'echo "$@" > {self.bin}/lock.args; exit {rc}'),
                        (self.bin / "xvfb-run", 'shift; exec "$@"')):
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(f"#!/bin/sh\n{does}\n")
            f.chmod(0o755)
        self.write("guard/cs2_guard/tests/test_bank.py", "")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", "commit", "-qm", "y")

    def lock_args(self) -> str:
        return (self.bin / "lock.args").read_text().strip()

    def test_the_locks_tests_run_in_its_own_venv_only(self) -> None:
        self.lock_python()
        self.assertEqual(self.run_it("guard/cs2_guard/_bank.py"), (0, "", ""))
        self.assertEqual(self.lock_args(), "-m pytest -q --tb=short -p no:cacheprovider cs2_guard/tests/test_bank.py")
        rc, _app, py = self.run_it("guard/cs2_guard/tests/test_bank.py", "tests/test_x.py")
        self.assertEqual((rc, py), (0, "run pytest -q --tb=short tests/test_x.py"))

    def test_a_lock_module_without_a_test_of_its_name_runs_them_all(self) -> None:
        self.lock_python()
        self.assertEqual(self.run_it("guard/cs2_guard/_new.py")[0], 0)
        self.assertEqual(self.lock_args(), "-m pytest -q --tb=short -p no:cacheprovider")

    def test_no_lock_venv_fails(self) -> None:
        self.assertEqual(self.run_it("guard/cs2_guard/_bank.py")[0], 1)

    def test_a_lock_failure_fails(self) -> None:
        self.lock_python(rc=1)
        self.assertEqual(self.run_it("guard/cs2_guard/_bank.py", "tests/test_x.py")[0], 1)
