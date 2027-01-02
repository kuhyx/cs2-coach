"""Is the plugin on the server built from the code the coach scores with? (review 1797609176, idea 1797609176-2)

Review 1797609176: no rep row had a "stage", so the slow-start ladder (idea 1797606066-3, pushed minutes
before) never ran on the server; coach.tradestage read every row as full speed, spot 9 cleared in 2 reps,
and the drill's text told him of a ladder he never got. Nothing said the server ran an older build.

tools/peekserver/install.sh builds each plugin with -p:DrillBuild=<source_id(plugin)> (`python3 -m
coach.pluginbuild <Plugin>`), an assembly metadata a CHECKED plugin reads at load and writes in its ready row,
{"event": "ready", "build": <id>} (plugins/TradeDrill/TradeDrill.Build.cs), again on each hot reload.
coach.serverdrills.evidence then compares the session's last ready row with the id of the checkout's
sources: another build (or none) is "stale_plugin" in the evidence, its "why", and verified false; the
coach tells him once on the desktop, "OLD PLUGIN" (pluginready.warn), as the ready row comes in, before
the first rep. It does not rebuild and redeploy itself: a plugin reaches the live server only through
`e2e.py --deploy` after every check passed (CLAUDE.md). coach.history records such a session as
"stale_plugin", not his attempt; its minutes still pay the lock.
"""
from __future__ import annotations

import hashlib
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CHECKED = ("TradeDrill",)   # plugins whose ready row names their build
LINKED = re.compile(r'Include="\.\./([A-Za-z]+/[^"*]+\.cs)"')   # a file the .csproj takes from another plugin


def sources(plugin: str, root: Path = REPO) -> list[Path]:
    """What the plugin's DLL is built from: its own .cs and .csproj (no obj/, bin/), DrillCore's .cs, and the
    files its .csproj links from another plugin (TradeDrill: PeekReplay/FirstStop.cs)."""
    plugins = root / "plugins"
    own = [f for f in (plugins / plugin).rglob("*") if f.suffix in (".cs", ".csproj")
           and not {"obj", "bin"} & set(f.relative_to(plugins / plugin).parts)]
    linked = [plugins / m for p in own if p.suffix == ".csproj" for m in LINKED.findall(p.read_text())]
    return sorted({*own, *(plugins / "DrillCore").glob("*.cs"), *linked}, key=lambda f: f.relative_to(plugins).as_posix())


def source_id(plugin: str, root: Path = REPO) -> str:
    """The build id of the plugin's sources: 12 hex of a sha1 over each file's path (under plugins/) and bytes."""
    h = hashlib.sha1()  # nosemgrep: insecure-hash-algorithm-sha1 -- a content id or cache key, not security
    for f in sources(plugin, root):
        h.update(f.relative_to(root / "plugins").as_posix().encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()[:12]


def running(rows: list[dict]) -> str | None:
    """The build the session's plugin last loaded with ("" a build without one; None: no ready row yet)."""
    ready = [r for r in rows if r.get("event") == "ready"]
    return str(ready[-1].get("build") or "") if ready else None


def current(plugin: str, rows: list[dict], root: Path = REPO) -> bool:
    """The plugin's last ready row names the build of these sources."""
    return running(rows) == source_id(plugin, root)


def judge(plugin: str, rows: list[dict], ev: dict, root: Path = REPO) -> None:
    """coach.serverdrills.evidence, in place: a CHECKED plugin loaded with another build is "stale_plugin"
    (its build, the sources' id), unverified. No ready row yet: nothing to judge (coach.pluginready)."""
    if plugin not in CHECKED or (have := running(rows)) is None or have == (want := source_id(plugin, root)):
        return
    ev["stale_plugin"] = {"plugin": plugin, "running": have, "source": want}
    ev["why"], ev["verified"] = "stale_plugin", False


def warn(a: dict, ev: dict, save: Callable[[dict], None], send: Callable[[str, str], None]) -> bool:
    """Once per session: the desktop notification that the plugin is an old build. True if sent."""
    if not (s := ev.get("stale_plugin")) or a.get("stale_plugin_t"):
        return False
    a["stale_plugin_t"] = time.time()
    save(a)
    send(f"OLD PLUGIN: {s['plugin']} is not the coach's build",
         f"The server runs build {s['running'] or '(none)'}, the code is {s['source']}: these reps won't count. "
         "Start the drill again from the coach.")
    return True


def main(argv: list[str]) -> None:
    """`python3 -m coach.pluginbuild <Plugin>`: its build id (tools/peekserver/install.sh)."""
    print(source_id(argv[0]))


if __name__ == "__main__":
    main(sys.argv[1:])
