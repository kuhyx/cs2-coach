"""tools/app_coverage.sh: what flutter gets (environment, bundles), and when tools/coverage.sh runs it and uv."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OWN = "test/services/app_player_test.dart"  # the real libmpv: a process of its own


class AppCoverageTest(unittest.TestCase):
    def test_flutter_gets_every_test_file_once_and_no_screen(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for sub in ("tools", "app/lib", "app/coverage", "bin"):
                (root / sub).mkdir(parents=True)
            shutil.copy(REPO / "tools" / "app_coverage.sh", root / "tools")
            (root / "app/lib/a.dart").write_text("")
            files = [f"test/x/t{i}_test.dart" for i in range(6)]
            for f in (*files, OWN):
                (root / "app" / f).parent.mkdir(parents=True, exist_ok=True)
                (root / "app" / f).write_text("")
            # the stub writes each run's coverage: the line is hit by the SITE_APP run only
            (root / "bin/flutter").write_text(f"""#!/bin/sh
[ "$1" = test ] || exit 0
env > {root}/env
echo "$@" >> {root}/args
out=coverage/lcov.info hits=0
for a in "$@"; do case "$a" in --coverage-path=*) out=${{a#*=}} hits=1 ;; esac; done
printf 'SF:lib/a.dart\\nDA:1,%s\\n' "$hits" > "$out"
""")
            (root / "bin/flutter").chmod(0o755)
            env = os.environ | {"PATH": f"{root}/bin:{os.environ['PATH']}", "DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-0"}
            r = subprocess.run(["bash", str(root / "tools/app_coverage.sh")], env=env, capture_output=True, text=True,
                               check=False)
            self.assertEqual((r.returncode, r.stdout), (0, "app coverage: 100 % of 1 lines\n"), r.stderr)
            runs = sorted((root / "args").read_text().splitlines(), key=lambda line: "SITE_APP" in line)
            ran, site = (line.split() for line in runs)  # the two runs, at once
            bundles = [(root / "app" / a).read_text() for a in ran if "/bundles/" in a]
            got = {line.split("=", 1)[0] for line in (root / "env").read_text().splitlines()}
        self.assertEqual((len(bundles), ran[-1]), (4, OWN))
        self.assertEqual(site[-1], "test/site")
        self.assertIn("--dart-define=SITE_APP=true", site)
        for f in files:  # each file imported once and its main in a group of its name, in one bundle
            n = files.index(f)
            self.assertEqual([(b.count(f"import '../../{f}' as t{n};"), b.count(f"group('{f}', t{n}.main);"))
                              for b in bundles if f in b], [(1, 1)])
        self.assertNotIn(OWN, "".join(bundles))
        self.assertEqual(got & {"DISPLAY", "WAYLAND_DISPLAY"}, set())

    def test_at_night_one_compiler_at_a_time_and_a_red_site_run_still_fails(self) -> None:
        # 2026-12-24: both at once, beside the other suites, passed the run's 4 GB and the kernel killed it
        for night, site_exit, want in (("1", 0, 0), ("1", 1, 1), ("0", 0, 0), ("0", 1, 1)):
            with self.subTest(night=night, site_exit=site_exit), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                for sub in ("tools", "app/lib", "app/test/x", "bin"):
                    (root / sub).mkdir(parents=True)
                shutil.copy(REPO / "tools" / "app_coverage.sh", root / "tools")
                (root / "app/lib/a.dart").write_text("")
                (root / "app/test/x/a_test.dart").write_text("")
                # each run says when it starts and ends; the site run is the one with a coverage path
                (root / "bin/flutter").write_text(f"""#!/bin/sh
[ "$1" = test ] || exit 0
out=coverage/lcov.info name=main code=0
case "$*" in *--coverage-path=*) out=coverage/lcov.site.info name=site code={site_exit} ;; esac
echo "$name starts" >> {root}/log
i=0  # the main run waits for the site run to start: 0.5 s at night (it must not), 20 s by day (a busy PC)
while [ $name = main ] && [ $i -lt {5 if night == "1" else 200} ] && ! grep -q site {root}/log; do sleep 0.1; i=$((i+1)); done
printf 'SF:lib/a.dart\\nDA:1,1\\n' > "$out"
echo "$name ends" >> {root}/log
exit $code
""")
                (root / "bin/flutter").chmod(0o755)
                env = os.environ | {"PATH": f"{root}/bin:{os.environ['PATH']}", "COVERAGE_ALL": night}
                r = subprocess.run(["bash", str(root / "tools/app_coverage.sh")], env=env, capture_output=True, text=True,
                                   check=False)
                self.assertEqual(r.returncode, want, r.stderr)
                log = (root / "log").read_text().splitlines()
                one_by_one = ["main starts", "main ends", "site starts", "site ends"]
                self.assertEqual(log == one_by_one, night == "1", log)


class CoverageTest(unittest.TestCase):
    """tools/coverage.sh in a small repo, with stubs that log a line when the app suite or uv runs."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.log = Path(tmp.name) / "log"
        self.log.write_text("")
        for sub in ("tools", "app", "tests/fixtures", "bin", "guard/scripts"):
            (self.root / sub).mkdir(parents=True)
        shutil.copy(REPO / "tools" / "coverage.sh", self.root / "tools")
        for f in ("tools/sizecheck.py", "tools/onesentence.py", "tests/test_a.py", "app/a.dart", "uv.lock", "pyproject.toml",
                  "guard/scripts/test.py", "tests/fixtures/round_brief.json"):
            (self.root / f).write_text("")
        (self.root / ".gitignore").write_text(".venv\n")
        self.script("tools/app_coverage.sh", f"echo app >> {self.log}; test ! -e app/bad")
        self.script("bin/uv", f"echo uv >> {self.log}; mkdir -p .venv/bin; ln -sf /bin/true .venv/bin/python")
        self.script("bin/pnpm", "")
        self.git("init", "-q")
        self.git("add", "-A")

    def script(self, name: str, body: str) -> None:
        (self.root / name).write_text(f"#!/bin/sh\n{body}\n")
        (self.root / name).chmod(0o755)

    def git(self, *args: str) -> None:
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def run_it(self, **env: str) -> tuple[int, list[str]]:
        """The exit code, and what ran."""
        self.log.write_text("")
        r = subprocess.run(["bash", str(self.root / "tools/coverage.sh")], capture_output=True, text=True, check=False,
                           env=os.environ | {"PATH": f"{self.root}/bin:{os.environ['PATH']}", "COVERAGE_ALL": "0"} | env)
        return r.returncode, sorted(self.log.read_text().split())

    def test_no_suite_gets_the_index_of_the_commit_being_made(self) -> None:
        """guard's pip cloned kuhyx/utils with git commit's GIT_INDEX_FILE: the commit's index held that repo."""
        dump = f"env | grep -oE '^GIT_(DIR|INDEX_FILE)' >> {self.log}"
        (self.root / "guard/scripts/test.py").write_text(f"import os; os.system({dump!r})")
        self.script("tools/app_coverage.sh", dump + "; true")
        self.script("bin/pnpm", dump + "; true")
        self.git("add", "-A")
        self.assertEqual(self.run_it(GIT_DIR=f"{self.root}/.git", GIT_INDEX_FILE=f"{self.root}/.git/index"), (0, ["uv"]))

    def test_an_app_that_passed_is_not_run_again(self) -> None:
        self.assertEqual(self.run_it(), (0, ["app", "uv"]))
        self.assertEqual(self.run_it(), (0, []))
        (self.root / "tests/fixtures/round_brief.json").write_text("new")  # app/'s test reads it
        self.git("add", "-A")
        self.assertEqual(self.run_it(), (0, ["app"]))
        self.assertEqual(self.run_it(COVERAGE_ALL="1"), (0, ["app"]))
        (self.root / "app/bad").write_text("")  # not in the index: never taken for the tree that passed
        self.assertEqual(self.run_it(), (1, ["app"]))
        self.git("add", "-A")
        self.assertEqual(self.run_it(), (1, ["app"]))
        self.assertEqual(self.run_it(), (1, ["app"]))  # a failed app/ is not recorded
        (self.root / "app/bad").unlink()
        (self.root / "app/a.dart").write_text("new")
        (self.root / "uv.lock").write_text("new")
        self.git("add", "-A")
        self.assertEqual(self.run_it(), (0, ["app", "uv"]))


if __name__ == "__main__":
    unittest.main()
