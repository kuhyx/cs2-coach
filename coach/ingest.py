"""Collect new demos (CS2 folder + ~/Downloads, .dem or .dem.bz2) and input logs, analyze what's new.

Usage: python -m coach.ingest      (idempotent; run by the systemd path unit)
"""
from __future__ import annotations

import bz2
import json
import shutil
import traceback
from pathlib import Path

from coach import analyze, inputs, setups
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
    """Reports from before coach.setups have no lost duels: analyze those demos again."""
    try:
        return "lost_duels" in json.loads(report.read_text())
    except (OSError, json.JSONDecodeError):
        return False


def main() -> None:
    collect()
    player = steamid64()
    MATCHES.mkdir(parents=True, exist_ok=True)
    for demo in sorted(DEMOS.glob("*.dem")):
        out = MATCHES / (demo.stem + ".json")
        if not player or (out.exists() and _has_duels(out)):
            continue
        try:
            out.write_text(json.dumps(analyze.analyze(demo, player), indent=1, default=str))
            print("analyzed", demo.name)
        except BaseException:  # noqa: BLE001 - one broken demo must not stop the rest
            print("FAILED", demo.name)
            traceback.print_exc()
    files = setups.write()  # peek spots from every lost duel so far
    if files:
        print("peek setups:", ", ".join(f.name for f in files), "->", setups.deploy(files))
    INPUT_REPORTS.mkdir(parents=True, exist_ok=True)
    for log in sorted(INPUTS.glob("*.csv.gz")) if INPUTS.exists() else []:
        out = INPUT_REPORTS / (log.name.removesuffix(".csv.gz") + ".json")
        if not out.exists():
            out.write_text(json.dumps(inputs.analyze_log(log), indent=1))
            print("analyzed input log", log.name)


if __name__ == "__main__":
    main()
