"""coach.rmkeys: three keys on Recoil Master that drop the primary and hand him a rifle, written into
the map's user hook by coach.rmspawn.arm() (a temp cfg folder: conftest points the real one away)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from coach import clipcfg, rmgun, rmkeys, rmspawn
from coach.paths import ROOT

D = {"id": "spray", "metric": "rungs_cleared", "launch": {"workshop": [{"id": 3100869952}]}}


def test_each_key_drops_then_gives_its_rifle() -> None:
    c = rmkeys.cfg()
    assert 'alias cs2coach_rm_ak47 "slot1; drop; give weapon_ak47; use weapon_ak47"\n' in c
    assert 'bind "INS" "cs2coach_rm_ak47"\n' in c
    assert 'bind "HOME" "cs2coach_rm_m4a1"\n' in c
    assert 'alias cs2coach_rm_m4a1_silencer "slot1; drop; give weapon_m4a1_silencer; use weapon_m4a1_silencer"\n' in c
    assert 'bind "PGUP" "cs2coach_rm_m4a1_silencer"\n' in c
    assert c.endswith('echo "[cs2-coach] Recoil Master: INS = AK-47, HOME = M4A4, PGUP = M4A1-S"\n')


def test_the_hook_carries_the_keys(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(rmspawn, "cfg_dir", lambda: tmp_path)
    rmgun.PTR.write_text(json.dumps({}))
    t = rmspawn.arm(D, "recoil_master").read_text()  # type: ignore[union-attr]
    assert t.index("mp_t_default_primary weapon_ak47\n") < t.index('bind "INS"')
    assert t.endswith(rmkeys.cfg())


def test_no_other_bind_in_the_coach_takes_these_keys() -> None:
    src = "".join(p.read_text() for p in (ROOT / "coach").glob("*.py") if p.name != "rmkeys.py")
    bound = {k.upper() for k in re.findall(r'bind\s+\\?"?([A-Za-z0-9_]+)', src)} | set(clipcfg.BINDS)
    assert bound and not bound & set(rmkeys.KEYS)
