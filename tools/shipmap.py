"""The drill e2es a coach/ change runs (tools/ship.py): those whose drill imports the module.

A self-tested drill's coach side is the modules of its ServerDrill callables (maps, session, score, gate,
its self-test's stage and checks) and every coach module they import, at module level or inside a
function, read from the source (ast, about 0.5 s for all of coach/). Two stops keep it to the drill:
- the e2e harness's own coach modules (what tools/peekserver/e2e.py and e2e_checks.py import, serverdrills
  among them, which imports every drill) are no drill's and are not followed: a change to them runs no e2e,
  as before, or every coach change would run every e2e (50-300 s of play each);
- `from coach.x import NAME, ...` with only UPPER_CASE names reads x's constants, not its code: x is the
  drill's, its own imports are not followed (peekreplay takes MAX_SPEED from analyze, not the round review).
  And a change to x that leaves its constants as they were is none to that drill (constants(); 2026-12-24: the key
  recorder's own loop ran the spray and strafe e2e, for the folder name coach.inputs takes from it).
- a change to a module runs the e2e only of a drill that uses a name of it the change is in (used(), same(): the name,
  what it is made of and calls there). Every module the drill reaches counts as a user, also one behind an unused name.
Before this (d917a44) no coach module ran an e2e: coach/nadeselfflash.py, which the nades FACE check calls.
"""
from __future__ import annotations

import ast
import subprocess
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


def used(path: Path, module: str) -> set[str] | None:
    """The names of coach/<module>.py a file uses; None: no telling (the module itself passed on, or a plain import)."""
    names: set[str] = set()
    tree = ast.parse(path.read_text())
    bound = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == "coach"
             for a in n.names if a.name == module}
    whole = 0
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module == f"coach.{module}":
            names |= {a.name for a in n.names}
        elif isinstance(n, ast.Import) and any(a.name == f"coach.{module}" for a in n.names):
            return None
        elif isinstance(n, ast.Name) and n.id in bound:
            whole += 1
        elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in bound:
            whole -= 1
            names.add(n.attr)
    return None if whole or "*" in names else names


def constants(source: str, names: set[str] | None = None) -> dict[str, list[str]]:
    """What a module's UPPER_CASE names (or `names`) are made of: every top-level statement that sets, changes or imports one of
    them or a name they use (a helper, another constant), without line numbers and comments."""
    made: dict[str, list[tuple[str, set[str]]]] = {}
    for s in ast.parse(source).body:
        uses = {n.id for n in ast.walk(s) if isinstance(n, ast.Name)}
        if isinstance(s, (ast.Import, ast.ImportFrom)):
            for a in s.names:
                made.setdefault((a.asname or a.name).split(".")[0], []).append((f"{getattr(s, 'module', '')} {a.name}", set()))
        elif isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            made.setdefault(s.name, []).append((ast.dump(s), uses))
        else:  # an assignment, or a call, a loop, an if or a try: of every name in it
            for name in uses | {(a.asname or a.name).split(".")[0] for n in ast.walk(s) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}:
                made.setdefault(name, []).append((ast.dump(s), uses))
    out, todo = {}, [n for n in made if n.isupper()] if names is None else list(names)
    while todo:
        if (n := todo.pop()) not in out:
            out[n] = [text for text, _ in made.get(n, [])]
            todo += [u for _, uses in made.get(n, []) for u in uses]
    return out


def _was(module: str) -> str:
    """coach/<module>.py where this branch left the upstream."""
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, check=True).stdout
    return git("show", f"{git('merge-base', 'HEAD', '@{upstream}').strip()}:coach/{module}.py")


def same_constants(module: str) -> bool:
    """coach/<module>.py has the constants it had where this branch left the upstream (False: new, gone, or no telling)."""
    return same(module)


def same(module: str, names: set[str] | None = None) -> bool:
    """same_constants(), or for `names`. For names a file with no change at all is no telling either."""
    try:
        old, new = _was(module), (REPO / "coach" / f"{module}.py").read_text()
        return (names is None or old != new) and constants(old, names) == constants(new, names)
    except (OSError, SyntaxError, subprocess.CalledProcessError):
        return False


def drill_modules(drills: dict) -> dict[str, set[str]]:
    """Per self-tested drill (coach.serverdrills.DRILLS): the coach modules its server side and checks import."""
    return {k: seen for k, (seen, _) in _reach(drills).items()}


def _own(drills: dict) -> dict[str, set[str]]:
    """Per drill: the modules of its own callables."""
    return {k: {f.__module__.removeprefix("coach.") for f in (d.maps, d.session, d.score, d.gate, d.selftest.stage, d.selftest.checks) if f}
            for k, d in drills.items() if d.selftest}


def _reach(drills: dict) -> dict[str, tuple[set[str], set[str]]]:
    """drill_modules(), and those of them whose code it uses, not only the constants."""
    graph = {p.stem: imports(p) for p in (REPO / "coach").glob("*.py")}
    harness = {m for f in HARNESS for m in imports(REPO / f)}
    out = {}
    for k, own in _own(drills).items():
        todo = list(own - harness)
        seen, followed = set(todo), set(todo)
        while todo:
            for m, code in graph.get(todo.pop(), {}).items():
                if m not in harness:
                    seen.add(m)
                    if code and m not in followed:
                        followed.add(m)
                        todo.append(m)
        out[k] = seen, followed
    return out


def coach_drills(paths: list[str], drills: dict) -> list[str]:
    """The self-tested drills that import a changed coach/<module>.py."""
    changed = {p.removeprefix("coach/").removesuffix(".py") for p in paths
               if p.startswith("coach/") and p.endswith(".py") and p.count("/") == 1}
    if not changed:
        return []
    kept = {m for m in changed if same_constants(m)}
    own = _own(drills)

    def runs(k: str, m: str, code: set[str]) -> bool:
        if m in own[k]:
            return True
        uses = [used(REPO / "coach" / f"{f}.py", m) for f in code if (REPO / "coach" / f"{f}.py").is_file()]
        return None in uses or not same(m, set().union(*(u for u in uses if u)))

    return sorted(k for k, (seen, code) in _reach(drills).items()
                  if changed & seen - code - kept or any(runs(k, m, code) for m in changed & code))
