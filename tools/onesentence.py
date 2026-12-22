"""One sentence on the HUD, checked in the drill plugins' source (CLAUDE.md "One sentence on the HUD").

Fails on a `new Drill<...>` without `BigHud = true` and `OneSentence = true`, and on a string literal whose
first line holds two sentences (the lines after a break are not on the HUD: DrillCore sends them to his
console). Literals of the console, trace and log calls are not on the HUD and are not checked. Run by
tools/coverage.sh (the git hooks) and .github/workflows/one-sentence.yml. Text put together at run time is
DrillCore's to cut (plugins/DrillCore/Sentence.cs, the same sentence-end rule).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
END = re.compile(r"""(?:(?<=\S[.!?])|(?<=\S[.!?]["')\]]))(?<!\bvs\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bapprox\.)\s+(?=\S)""")
TOKEN = re.compile(r"""//[^\n]*|/\*.*?\*/|'(?:\\.|[^'\\])'|(?P<open>\$@"|@\$"|\$"|@"|")""", re.S)
OFF_HUD = re.compile(r"\b(?:Console|Trace|PrintToConsole|Log\w*|\w*Exception)\s*\($")
DRILL = re.compile(r"\bnew\s+Drill<[^>]*>\s*\([^)]*\)")


def literal(src: str, i: int, prefix: str, found: list[tuple[int, str]]) -> int:
    """Read the string whose opening ends at i into `found` (its holes' strings too); the index after it."""
    start, text = i, []
    while i < len(src):
        c = src[i]
        if c == "\\" and "@" not in prefix:
            text.append("\n" if src[i + 1] == "n" else src[i + 1])
            i += 2
        elif c == '"' and "@" in prefix and src[i + 1:i + 2] == '"':
            text.append('"')
            i += 2
        elif c == '"':
            break
        elif c in "{}" and "$" in prefix and src[i + 1:i + 2] == c:
            text.append(c)
            i += 2
        elif c == "{" and "$" in prefix:
            i = hole(src, i + 1, found)
            text.append("{}")
        else:
            text.append(c)
            i += 1
    found.append((start, "".join(text)))
    return i + 1


def hole(src: str, i: int, found: list[tuple[int, str]]) -> int:
    """Skip an interpolation hole from i (after its brace), reading the strings in it."""
    depth = 1
    while i < len(src) and depth:
        m = TOKEN.match(src, i)
        if m and m["open"]:
            i = literal(src, m.end(), m["open"], found)
        elif m:
            i = m.end()
        else:
            depth += {"{": 1, "}": -1}.get(src[i], 0)
            i += 1
    return i


def scan(src: str) -> tuple[str, list[tuple[int, str]]]:
    """(the code with comments and strings blanked, the strings as (offset, text))."""
    code, found, i = list(src), [], 0
    while m := TOKEN.search(src, i):
        i = literal(src, m.end(), m["open"], found) if m["open"] else m.end()
        code[m.start():i] = re.sub(r"[^\n]", " ", src[m.start():i])
    return "".join(code), found


def off_hud(code: str, at: int) -> bool:
    """Whether offset `at` is an argument of a console, trace or log call."""
    depth = 0
    for i in range(at - 1, -1, -1):
        c = code[i]
        if c in ";{}" and not depth:
            return False
        if c == ")":
            depth += 1
        elif c == "(":
            if depth:
                depth -= 1
            elif OFF_HUD.search(code[:i + 1]):
                return True
    return False


def initializer(code: str, i: int) -> str:
    """The `{...}` object initializer at i ("" for none)."""
    rest = code[i:].lstrip()
    if not rest.startswith("{"):
        return ""
    depth = 0
    for j, c in enumerate(rest):
        depth += {"{": 1, "}": -1}.get(c, 0)
        if not depth:
            return rest[:j + 1]
    return rest


def problems(name: str, src: str) -> list[str]:
    code, found = scan(src)

    def line(at: int) -> int:
        return src.count("\n", 0, at) + 1

    out = []
    for m in DRILL.finditer(code):
        init = initializer(code, m.end())
        out += [f"{name}:{line(m.start())}: new Drill<> without {flag} = true"
                for flag in ("BigHud", "OneSentence") if not re.search(rf"\b{flag}\s*=\s*true\b", init)]
    for at, text in sorted(found):
        row = text.split("\n")[0].strip()  # a later line goes to his console (Sentence.cs)
        if END.search(row) and not off_hud(code, at - 1):
            out.append(f"{name}:{line(at)}: two sentences in one HUD line: {row!r}")
    return out


def check(repo: Path) -> list[str]:
    files = sorted(p for p in (repo / "plugins").rglob("*.cs") if not {"bin", "obj"} & set(p.parts))
    return [e for p in files for e in problems(str(p.relative_to(repo)), p.read_text(encoding="utf-8-sig"))]


def main(repo: Path = REPO) -> int:
    found = check(repo)
    for e in found:
        print(e, file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
