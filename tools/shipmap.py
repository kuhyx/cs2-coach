"""The drill e2es a coach/ change runs (tools/ship.py): those whose drill imports the module.

A self-tested drill's coach side is the modules of its ServerDrill callables (maps, session, score, gate,
its self-test's stage and checks) and every coach module they import, at module level or inside a
function, read from the source (ast, about 0.5 s for all of coach/). Two stops keep it to the drill:
- the e2e harness's own coach modules (what tools/peekserver/e2e.py and e2e_checks.py import, serverdrills
  among them, which imports every drill) are no drill's and are not followed: a change to them runs no e2e,
  as before, or every coach change would run every e2e (50-300 s of play each);
- `from coach.x import NAME, ...` with only UPPER_CASE names reads x's constants, not its code: x is the
  drill's, its own imports are not followed (peekreplay takes MAX_SPEED from analyze, not the round review).
Before this (d917a44) no coach module ran an e2e: coach/nadeselfflash.py, which the nades FACE check calls.
"""
from __future__ import annotations

import ast
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HARNESS = ("tools/peekserver/e2e.py", "tools/peekserver/e2e_checks.py")


def imports(path: Path) -> dict[str, bool]:
    """The coach modules a file imports, each True when its code is used, False for its constants only."""
    out: dict[str, bool] = {}
    for n in ast.walk(ast.parse(path.read_text())):
        if isinstance(n, ast.ImportFrom) and n.module == "coach":
            out |= {a.name: True for a in n.names}
        elif isinstance(n, ast.ImportFrom) and (n.module or "").startswith("coach."):
            m = n.module.split(".")[1]
            out[m] = out.get(m, False) or not all(a.name.isupper() for a in n.names)
        elif isinstance(n, ast.Import):
            out |= {a.name.split(".")[1]: True for a in n.names if a.name.startswith("coach.")}
    return out


def drill_modules(drills: dict) -> dict[str, set[str]]:
    """Per self-tested drill (coach.serverdrills.DRILLS): the coach modules its server side and checks import."""
    graph = {p.stem: imports(p) for p in (REPO / "coach").glob("*.py")}
    harness = {m for f in HARNESS for m in imports(REPO / f)}
    out = {}
    for k, d in drills.items():
        if not d.selftest:
            continue
        fns = (d.maps, d.session, d.score, d.gate, d.selftest.stage, d.selftest.checks)
        todo = list({f.__module__.removeprefix("coach.") for f in fns if f} - harness)
        seen, followed = set(todo), set(todo)
        while todo:
            for m, code in graph.get(todo.pop(), {}).items():
                if m not in harness:
                    seen.add(m)
                    if code and m not in followed:
                        followed.add(m)
                        todo.append(m)
        out[k] = seen
    return out


def coach_drills(paths: list[str], drills: dict) -> list[str]:
    """The self-tested drills that import a changed coach/<module>.py."""
    changed = {p.removeprefix("coach/").removesuffix(".py") for p in paths
               if p.startswith("coach/") and p.endswith(".py") and p.count("/") == 1}
    if not changed:
        return []
    return sorted(k for k, mods in drill_modules(drills).items() if mods & changed)
