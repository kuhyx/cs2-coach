"""coach.nadebiasclass: the bias line from the throw's own grenade type (review 1797771266: his
molotov throws showed the flash line "Ramp Fash From T Ramp + 3 more: 8 misses LOW")."""
from __future__ import annotations

import re
from pathlib import Path

from coach import nadebias as B
from coach import nadebiasclass as C

CS = (Path(__file__).resolve().parent.parent / "plugins/NadeDrill/BiasClass.cs").read_text()
RAMP = "T Ramp Flash From T Ramp (stand still, left click)"


def miss(dp: float, label: str, nade: str, dy: float = 0.0) -> dict:
    return {"map": "de_mirage", "label": label, "nade": nade, "view": "blind", "landed": False, "dpitch": dp, "dyaw": dy}


def landed(label: str, nade: str) -> dict:
    return {"map": "de_mirage", "label": label, "nade": nade, "view": "blind", "landed": True}


FLASHES = [miss(2.0, RAMP, "flashbang"), miss(2.5, "T Window Flash", "flashbang"), miss(3.0, RAMP, "flashbang"),
           miss(1.5, "T Jungle Flash", "flashbang"), miss(2.2, "T Con Flash", "flashbang")] * 2   # 10: Ramp the most
MOLLIES = [miss(2.3, "T Close & Fence Molotov", "molotov"), miss(2.4, "T Goose Molotov", "molotov"),
           miss(2.2, "T Close & Fence Molotov", "incgrenade")]


def test_of() -> None:
    assert [C.of(n) for n in ("smokegrenade", "flashbang", "molotov", "incgrenade", "hegrenade", "decoy", None, 3)] \
        == ["smoke", "flash", "molotov", "molotov", "he", None, None, None]
    assert re.findall(r'"(\w+)"(?: or "\w+")? => "(\w+)"', CS) + re.findall(r'or "(\w+)" => "(\w+)"', CS) \
        == [(k, v) for k, v in C.CLASS.items() if k != "incgrenade"] + [("incgrenade", "molotov")]   # BiasClass.Of's table
    assert dict(re.findall(r'\["(\w+)"\] = "([A-Z ]+)"', CS)) == C.PLURAL and f'"{C.OTHER}"' in CS and f'"{C.PREFIX}{{' in CS


def test_own_class_line() -> None:
    """His molly misses make the molly line: the flashes' line never shows on it."""
    rows = FLASHES + MOLLIES
    assert C.line(rows, None, "molotov") == "Close & Fence Molotov + 1 more: 3 misses LOW (avg 2°): check the height anchor"
    assert C.line(rows, None, "incgrenade") == C.line(rows, None, "molotov")
    assert C.line(rows, None, "flashbang") == B.line(FLASHES) == "Ramp Flash From T Ramp + 3 more: 10 misses LOW (avg 2°): check the height anchor"


def test_too_few_of_the_class_borrows_with_the_prefix() -> None:
    rows = FLASHES + MOLLIES[:2]
    assert C.line(rows, None, "molotov") == "From your FLASHES: Ramp Flash From T Ramp + 3 more: 10 misses LOW (avg 2°): check the height anchor"
    assert C.line(rows, None, "molotov") == C.line(FLASHES, None, "molotov")
    smokes = [miss(-3.0, "T Top Mid Smoke", "smokegrenade"), miss(-2.0, "T Stairs Smoke", "smokegrenade")]
    mixed = [miss(-3.0, "x", "flashbang"), miss(-4.0, "y", "flashbang"), *smokes, miss(-2.0, "z", None)]   # type: ignore[arg-type]
    assert C.line(mixed, None, "hegrenade") == "From your FLASHES and SMOKES and OTHER NADES: z + 4 more: 5 misses HIGH (avg 3°): check the height anchor"
    assert C.line(smokes, None, "molotov") is None   # the other classes have no line either
    assert C.line([], None, "molotov") is None


def test_own_class_without_a_line_borrows_nothing() -> None:
    """MIN small misses of his own class and no shared way: no line, the flashes' isn't shown."""
    split = [miss(3.0, "a", "molotov"), miss(-3.0, "b", "molotov"), miss(3.0, "c", "molotov")]
    assert C.line(FLASHES + split, None, "molotov") is None
    stale = MOLLIES + [landed("T Goose Molotov", "molotov")] * 8   # expired by his own clean throws
    assert C.line(FLASHES + stale, None, "molotov") is None


def test_a_molotov_hud_never_names_a_flash_lineup_without_the_prefix() -> None:
    """Over every cut of flash and molly throws, a molotov's line naming a flash lineup starts "From your"."""
    flash_names = {"Ramp Flash From T Ramp", "Window Flash", "Jungle Flash", "Con Flash"}
    mixes = [FLASHES[:k] + MOLLIES[:j] for k in range(len(FLASHES) + 1) for j in range(len(MOLLIES) + 1)]
    mixes += [MOLLIES[:j] + FLASHES[:k] for k in range(len(FLASHES) + 1) for j in range(len(MOLLIES) + 1)]
    seen = 0
    for rows in mixes:
        text = C.line(rows, None, "molotov")
        if text and any(n in text for n in flash_names):
            seen += 1
            assert text.startswith("From your FLASHES: "), text
    assert seen


def test_score_line_is_the_newest_throws_class() -> None:
    assert B.score(FLASHES + MOLLIES)["aim_bias"]["line"] == C.line(FLASHES + MOLLIES, None, "molotov")
    assert B.score(MOLLIES + FLASHES)["aim_bias"]["line"] == B.line(FLASHES)
