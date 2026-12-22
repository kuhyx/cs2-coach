"""The throw type said as what to do, and the switch practised (NadeDrill TechSwitch.cs, review
1797769308: 3 of 4 misses were the wrong throw type with good aim: T Ramp, a stand-still lineup, jumped
twice, up 139 and 163 u/s, aim 0.8 to 1.2° off; Cart, a jumpthrow, was not jumped, up 0 u/s; the why
said "no jump" / "jump", which reads as what he did, and he jumped again on the very next Ramp throw).

The why's throw-type part says what to do, stand() / jump(): "STAND-STILL lineup: you jumped (up 139
u/s)", "JUMPTHROW: you didn't jump (up 0 u/s)"; it comes first in the why and is the first line of the
result, in red. A miss whose only fix is the throw type (aim within SWITCH_DEG of his centred box) puts
its lineup on the switch: each blind lap serves it right after a lineup of the other type, order();
those rows say "tech_switch": true, SWITCH_CLEAR of them landed in a row take it off.

Self-test: stage() is a copy of FLASH, a stand-still flash that bursts in the air (else the first spot;
a jumped smoke rolled to rest on its target anyway, e2e 2026-12-22: 32.8 u), whose first throw the
plugin's bot throws jumped, TEST_VZ up, on the exact angles; checks() reads its rows.
"""
from __future__ import annotations

SWITCH_DEG, SWITCH_CLEAR, TEST_VZ = 1.5, 2, 250.0   # the plugin's TechHint.SwitchDeg, SwitchClear, TestTechVz
SWITCH = " (switch)"   # the staged copy's label ends so (TechHint.Test)
FLASH = "Car Bottom Flash"   # de_dust2's CT A flash (coach.nadeselfflash.SPOT): exact, it bursts 0.3 u from its target


def stand(vz: float) -> str:
    """TechHint.Stand: a stand-still lineup thrown jumped."""
    return f"STAND-STILL lineup: you jumped (up {vz:.0f} u/s)"


def jump(vz: float) -> str:
    """TechHint.Jump: a jumpthrow not jumped."""
    return f"JUMPTHROW: you didn't jump (up {max(0.0, vz):.0f} u/s)"


def order(lap: list[int], jumps: list[bool], switching: list[int]) -> list[int]:
    """TechHint.Order: each lineup on the switch right after one of the other type not used as a lead
    yet; it and a lead of the other type are pulled in when the lap has none."""
    sw = sorted({i for i in switching if 0 <= i < len(jumps)})
    if not sw:
        return lap
    every = list(dict.fromkeys(lap + sw))
    for x in sw:
        other = [i for i in range(len(jumps)) if jumps[i] != jumps[x]]
        if other and not any(jumps[i] != jumps[x] for i in every):
            every.append(other[0])
    out, used, left = [i for i in every if i not in sw], set(), list(sw)
    moved = True
    while moved and left:
        moved = False
        for x in list(left):
            at = next((k for k, i in enumerate(out) if jumps[i] != jumps[x] and i not in used), None)
            if at is None:
                continue
            moved = True
            used.add(out[at])
            out.insert(at + 1, x)
            left.remove(x)
    return out + left


def stage(first: dict, spots: list[dict]) -> dict:
    """FLASH from `spots` (the map's) again, else `first`; its first throw jumped."""
    s = next((s for s in spots if s["nade"] == "flashbang" and FLASH in s["label"]), first)
    return {**s, "label": s["label"] + SWITCH}


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the plugin's throw rows (with "landed"), in order, promoted ones too (Promote.cs: a switch rep may be one)."""
    thrown = [r for r in rows if r.get("how") != "stuck"]
    own = [r for r in thrown if str(r.get("label")).endswith(SWITCH)]
    tagged = [k for k, r in enumerate(thrown) if r.get("tech_switch")]
    return [("a stand-still lineup thrown jumped missed, its why first said what to do: " + stand(TEST_VZ),
             bool(own) and own[0].get("landed") is False and own[0].get("vz") == TEST_VZ
             and str(own[0].get("why")).startswith(stand(TEST_VZ))),
            ("its blind-lap reps came right after a lineup of the other type, \"tech_switch\": true, on no other row",
             bool(tagged) and len(tagged) <= SWITCH_CLEAR
             and all(str(thrown[k].get("label")).endswith(SWITCH) and thrown[k].get("retest_why") == "lap" and k > 0
                     and not str(thrown[k - 1].get("label")).endswith(SWITCH) for k in tagged)
             and all("tech_switch" in r for r in thrown))]
