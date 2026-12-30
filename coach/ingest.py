"""Collect new demos (Valve's via coach.matchfetch, CS2 folder, ~/Downloads, .dem or .dem.bz2) and input
logs, analyze what's new.

Usage: python -m coach.ingest      (idempotent; run by the systemd path unit)
"""
from __future__ import annotations

import bz2
import json
import shutil
import subprocess
import traceback
from pathlib import Path

from coach import (analyze, dmdrill, gamecredit, inputs, matchfetch, nadedrill, peekreplay, review, roundkinds, setups,
                   spraydrill, strafedrill, throws, timingsdrill, tradedrill, utildrill, verdict, xhairreplay)
from coach.inputrec import INPUTS
from coach.paths import DEMOS, MATCHES, REPORTS, cs2_dir, steamid64

INPUT_REPORTS = REPORTS / "inputs"


def sources() -> list[Path]:
    found: list[Path] = []
    cs2 = cs2_dir()
    if cs2:
        found += [p for p in (cs2 / "game" / "csgo").rglob("*.dem") if "_test" not in p.parts]
    dl = Path.home() / "Downloads"
    found += list(dl.glob("*.dem")) + list(dl.glob("*.dem.bz2"))
    return found


def collect() -> list[Path]:
    DEMOS.mkdir(exist_ok=True)
    new = []
    for src in sources():
        name = src.name.removesuffix(".bz2")
        dst = DEMOS / name
        if dst.exists():
            continue
        if src.suffix == ".bz2":
            with bz2.open(src) as i, open(dst, "wb") as o:
                shutil.copyfileobj(i, o)
        else:
            shutil.copy2(src, dst)
        new.append(dst)
    return new


def _has_duels(report: Path) -> bool:
    """Reports from before coach.setups / coach.duels lack lost duels or their traces: analyze again."""
    try:
        duels = json.loads(report.read_text()).get("lost_duels")
    except (OSError, json.JSONDecodeError):
        return False
    return duels is not None and (not duels or "trace" in duels[0] or "killer" in duels[0])


def _current(report: Path) -> bool:
    """Also the throws (with their enemies), round paths, kill guns and trade chances (with their
    sight, coach.trades seen_s, and the closer enemies and height, coach.tradebusy) the nade, utility, timings, DM
    and trade drills need; every death flag's weapon in his hand (coach.roundout); his moving first shots
    (coach.matchmoving) for the strafe drill."""
    try:
        m = json.loads(report.read_text())
    except (OSError, json.JSONDecodeError):
        return False
    return _has_duels(report) and all(k in m for k in ("throws", "paths", "kill_weapons", "trade_chances", "moving_at")) \
        and all("enemies" in t for t in throws.util(m["throws"])) \
        and all("seen_s" in c and "busy" in c and "killer_dz" in c for c in m["trade_chances"]) \
        and all("other" in d["trace"] for d in m.get("lost_duels") or [] if "trace" in d) \
        and all("in_hand" in f or f.get("kind") in ("trade", *roundkinds.ROUND) for f in m.get("flagged_rounds") or [])


def duplicates(demos: list[Path]) -> set[str]:
    """Demos of a match already there under a longer name: Valve's download <id>_<res>.dem next to
    the in-game match730_<id>_<res>_<server>.dem (the same Dust2 twice in the charts, 2026-12-17)."""
    stems = [d.stem for d in demos]
    return {s for s in stems if any(s != t and s in t for t in stems)}


def add_verdicts(fresh: set[str]) -> None:
    """Every report gets its plain-words verdict (kept current); a fresh one is also a notification."""
    for out in sorted(MATCHES.glob("*.json")):
        try:
            m = json.loads(out.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        v = verdict.verdict(m)
        if m.get("verdict") != v:
            m["verdict"] = v
            out.write_text(json.dumps(m, indent=1, default=str))
        if out.stem in fresh:
            notify(v)


def notify(v: dict) -> None:
    head, _, body = v["summary"].partition(": ")
    try:
        subprocess.run(["notify-send", "-a", "cs2-coach", "-i", "applications-games", f"cs2-coach: {head}",
                        body + "\nMore in the coach, Matches."], timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        pass


def main() -> None:
    print("match demos:", matchfetch.fetch())  # Valve's demos of his matches (skips while CS2 runs)
    collect()
    player = steamid64()
    MATCHES.mkdir(parents=True, exist_ok=True)
    fresh: set[str] = set()
    demos = sorted(DEMOS.glob("*.dem"))
    twice = duplicates(demos)
    for demo in demos:
        out = MATCHES / (demo.stem + ".json")
        if demo.stem in twice:
            out.unlink(missing_ok=True)
            continue
        if not player or (out.exists() and _current(out)):
            continue
        new = not out.exists()  # a match read again for a new field is no news: no notification
        try:
            out.write_text(json.dumps(analyze.analyze(demo, player), indent=1, default=str))
            if new:
                fresh.add(demo.stem)
            print("analyzed", demo.name)
        except BaseException:  # noqa: BLE001 - one broken demo must not stop the rest
            print("FAILED", demo.name)
            traceback.print_exc()
    add_verdicts(fresh)
    print("game minutes:", gamecredit.settle())  # Valve's matches pay the lock; a "match" it never had is voided
    files = setups.write()  # peek spots from every lost duel so far
    if files:
        print("peek setups:", ", ".join(f.name for f in files), "->", setups.deploy(files))
    # Spots for the server drills: from the duels with a trace, his throws, his rounds, his guns.
    for what, write in (("peek replays", peekreplay.write), ("xhair spots", xhairreplay.write),
                        ("strafe spots", strafedrill.write), ("spray spots", spraydrill.write),
                        ("nade spots", nadedrill.write), ("utility spots", utildrill.write),
                        ("timing routes", timingsdrill.write), ("trade spots", tradedrill.write),
                        ("dm guns", dmdrill.write)):
        if files := write():
            print(f"{what}:", ", ".join(f.name for f in files))
    INPUT_REPORTS.mkdir(parents=True, exist_ok=True)
    for log in sorted(INPUTS.glob("*.csv.gz")) if INPUTS.exists() else []:
        out = INPUT_REPORTS / (log.name.removesuffix(".csv.gz") + ".json")
        # Again once the log grew past its report: a run while CS2 still wrote it saw 0 shots
        # (the 21:04 log of two matches, 2026-12-15). And a report from before no-shooting
        # drills' clicks were dropped (no "no_shot_clicks"; review 1797515461's knife swings).
        if not out.exists() or out.stat().st_mtime < log.stat().st_mtime or _old_report(out):
            out.write_text(json.dumps(inputs.analyze_log(log), indent=1))
            print("analyzed input log", log.name)
    review.main()  # the practice review, after every CS2 session (prints its path)


def _old_report(out: Path) -> bool:
    try:
        return "no_shot_clicks" not in json.loads(out.read_text())
    except (OSError, ValueError, TypeError):
        return True


if __name__ == "__main__":
    main()
