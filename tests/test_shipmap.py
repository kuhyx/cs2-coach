"""tools/shipmap.py: a coach/ change runs the e2e of every drill whose coach side imports it."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location("shipmap", REPO / "tools" / "shipmap.py")
M = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(M)
sys.path.insert(0, str(REPO))
from coach import serverdrills  # noqa: E402


def test_imports() -> None:
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "m.py"
        f.write_text("import os\nimport coach.a\nfrom coach import b, c\nfrom coach.d import X, Y_Z\n"
                     "from coach.e import f\nfrom coach.g import H\nfrom coach.g import i\nfrom . import j\n"
                     "def k():\n    from coach.l import M\n")
        assert M.imports(f) == {"a": True, "b": True, "c": True, "d": False, "e": True, "g": True, "l": False}


def test_drill_modules() -> None:
    t = time.process_time()
    mods = M.drill_modules(serverdrills.DRILLS)
    assert time.process_time() - t < 5  # CPU s: on a loaded PC the wall clock measures the others
    assert sorted(mods) == sorted(k for k, d in serverdrills.DRILLS.items() if d.selftest)  # flashes: none
    assert {"nadedrill", "nadefresh", "nadetest", "nadeselfflash", "nadefragile"} <= mods["nades"]
    assert "strafegoal" in mods["strafe"] and "tradedrill" in mods["trade"]
    harness = {"serverdrills", "practice", "gui_data", "history", "today"}
    assert not any(harness & m for m in mods.values())  # serverdrills imports every drill
    assert "analyze" in mods["peeks"]  # peekreplay reads its MAX_SPEED ...
    assert "economy" not in mods["peeks"]  # ... not the round review analyze imports
    assert all(len(m) < 150 for m in mods.values())  # coach/ has 300+


def test_coach_drills(monkeypatch: pytest.MonkeyPatch) -> None:
    D = serverdrills.DRILLS
    monkeypatch.setattr(M, "_was", lambda m: (REPO / "coach" / f"{m}.py").read_text())  # whatever this checkout is changing
    assert M.coach_drills(["coach/nadeselfflash.py"], D) == ["nades", "util"]  # the nades FACE check calls it
    assert M.coach_drills(["coach/tradedrill.py", "coach/x.py", "README.md"], D) == ["trade"]
    assert M.coach_drills(["coach/practice.py", "coach/serverdrills.py"], D) == []
    assert M.coach_drills(["plugins/NadeDrill/A.cs", "coach/sub/nadedrill.py", "coach/nadedrill.txt"], D) == []
    assert len(M.coach_drills(["coach/peekreplay.py"], D)) == len(M.drill_modules(D))  # every drill imports it


BASE = "import os\nfrom coach.paths import ROOT\nD = ROOT / 'inputs'\ndef key(x):\n    return x\nKEYS = {key('w')}\ndef run():\n    return 1\n"


@pytest.mark.parametrize(("old", "new", "same"), [
    ("return 1", "return 2", True),                      # code no constant uses
    ("import os\n", "# a note\nimport os, signal\n", True),  # an import no constant uses
    ("'inputs'", "'keys'", False),
    ("return x", "return x + x", False),                 # the helper a constant calls
    ("coach.paths", "coach.other", False),               # where a constant's part comes from
    ("def run", "KEYS.add('s')\ndef run", False),        # changed after it is set
    ("def run", "try:\n    import x as ROOT\nexcept ImportError:\n    pass\ndef run", False),
    ("KEYS =", "NEW = 1\nKEYS =", False),
])
def test_constants(old: str, new: str, same: bool) -> None:
    assert old in BASE and (M.constants(BASE) == M.constants(BASE.replace(old, new, 1))) is same


def test_same_constants(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)
    monkeypatch.setattr(M, "REPO", tmp_path)
    f = tmp_path / "coach" / "m.py"
    f.parent.mkdir()
    f.write_text(BASE)
    git("init", "-q", "-b", "main")
    git("add", "-A")
    git("commit", "-q", "--no-verify", "-m", "a")
    assert not M.same_constants("m")  # no upstream: no telling
    git("branch", "up")
    git("branch", "-q", "-u", "up")
    f.write_text(BASE.replace("return 1", "return 2"))
    assert M.same_constants("m") and not M.same_constants("new")
    f.write_text(BASE.replace("'inputs'", "'keys'"))
    assert not M.same_constants("m")


def test_a_constants_only_import_counts_by_its_constants(monkeypatch: pytest.MonkeyPatch) -> None:
    """coach.inputs takes the folder and the keys from coach.inputrec: the recorder's loop is no drill's."""
    D = serverdrills.DRILLS
    monkeypatch.setattr(M, "same_constants", lambda m: True)
    assert M.coach_drills(["coach/inputrec.py"], D) == []
    assert {"spray", "strafe"} <= set(M.coach_drills(["coach/inputrec.py", "coach/inputs.py"], D))
    monkeypatch.setattr(M, "same_constants", lambda m: False)
    assert {"spray", "strafe"} <= set(M.coach_drills(["coach/inputrec.py"], D))


@pytest.mark.parametrize(("source", "names"), [
    ("from coach import m\nm.A + m.f(1)\n", {"A", "f"}),
    ("from coach import m as k, z\nk.A\nz.B\n", {"A"}),
    ("from coach.m import A, f\n", {"A", "f"}),
    ("from coach import m\ng(m)\n", None),
    ("from coach.m import *\n", None),
    ("import coach.m\n", None),
    ("import os\n", set()),
])
def test_used(tmp_path: Path, source: str, names: set[str] | None) -> None:
    (tmp_path / "f.py").write_text(source)
    assert M.used(tmp_path / "f.py", "m") == names


def test_only_a_drill_that_uses_the_changed_name_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    """The nade drills take LAND_R and load_lineups from coach/gamelog.py, not its score()."""
    now = (M.REPO / "coach/gamelog.py").read_text()
    runs = lambda old: M.coach_drills(["coach/gamelog.py"], serverdrills.DRILLS)  # noqa: E731
    for name, drills in (("def score(", False), ("LAND_R = ", True)):
        assert name in now
        was = now.replace(name, "OLD = 1\n" + (name.replace("(", "_(") if "(" in name else name + "1 + "), 1)
        monkeypatch.setattr(M, "_was", lambda m, was=was: was)
        assert ("nades" in runs(was)) is drills
