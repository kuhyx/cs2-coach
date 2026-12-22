"""tools/shipmap.py: a coach/ change runs the e2e of every drill whose coach side imports it."""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import time
from pathlib import Path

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
    t = time.monotonic()
    mods = M.drill_modules(serverdrills.DRILLS)
    assert time.monotonic() - t < 5
    assert sorted(mods) == sorted(k for k, d in serverdrills.DRILLS.items() if d.selftest)  # flashes: none
    assert {"nadedrill", "nadefresh", "nadetest", "nadeselfflash", "nadefragile"} <= mods["nades"]
    assert "strafegoal" in mods["strafe"] and "tradedrill" in mods["trade"]
    harness = {"serverdrills", "practice", "gui_data", "history", "today"}
    assert not any(harness & m for m in mods.values())  # serverdrills imports every drill
    assert "analyze" in mods["peeks"]  # peekreplay reads its MAX_SPEED ...
    assert "economy" not in mods["peeks"]  # ... not the round review analyze imports
    assert all(len(m) < 150 for m in mods.values())  # coach/ has 300+


def test_coach_drills() -> None:
    D = serverdrills.DRILLS
    assert M.coach_drills(["coach/nadeselfflash.py"], D) == ["nades", "util"]  # the nades FACE check calls it
    assert M.coach_drills(["coach/tradedrill.py", "coach/x.py", "README.md"], D) == ["trade"]
    assert M.coach_drills(["coach/practice.py", "coach/serverdrills.py"], D) == []
    assert M.coach_drills(["plugins/NadeDrill/A.cs", "coach/sub/nadedrill.py", "coach/nadedrill.txt"], D) == []
    assert len(M.coach_drills(["coach/peekreplay.py"], D)) == len(M.drill_modules(D))  # every drill imports it
