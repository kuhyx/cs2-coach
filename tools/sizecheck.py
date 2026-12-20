"""A file the change touches stays at 15000 bytes or less (CLAUDE.md "Limits"). tools/coverage.sh feeds it the
changed file names on stdin, one per line (the literal line ALL, "every suite", is no file): git never checked
this and the editor hook skips a rebase's merge, so files crept over the limit. Only the changed files are
read (cheap). Skipped: a path that is gone (a delete), a binary file (a NUL in its first 8000 bytes) and a
generated *.lock file (uv.lock, pubspec.lock).

    python3 tools/sizecheck.py < names
"""
from __future__ import annotations

import sys
from pathlib import Path

LIMIT = 15000
ROOT = Path(__file__).resolve().parent.parent


def over(names: list[str], root: Path = ROOT, limit: int = LIMIT) -> list[tuple[str, int]]:
    """(name, bytes) of each changed text file over the limit, in the order given."""
    found = []
    for name in names:
        path = root / name
        if name == "ALL" or name.endswith(".lock") or not path.is_file():
            continue
        data = path.read_bytes()
        if len(data) > limit and b"\0" not in data[:8000]:
            found.append((name, len(data)))
    return found


def main() -> int:
    big = over(sys.stdin.read().split("\n"))
    for name, size in big:
        print(f"{name}: {size} bytes, {size - LIMIT} over the {LIMIT} limit: move one part into a new file", file=sys.stderr)
    return 1 if big else 0


if __name__ == "__main__":
    sys.exit(main())
