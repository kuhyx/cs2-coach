"""The spray drill's active minutes: a rifle spray while playing (idea 1797775445-3).

Review 1797775445: 45.5 min on the map and 38 active, yet his video at 1480, 1708 and 1936 s
showed CS2's Esc menu (a news site on his second screen): any key or mouse move made a minute
active, as the nades did before their idle clock (coach.nadeidle). So a spray session's minute
with input on the map is active only when it has a mouse1 hold of HOLD_S or more on a rifle
(the gun from GSI, ev["guns_t"]; unread: not held against him) pressed while GSI's
player.activity was "playing" (the last sample before it; none: playing). Every other input
minute is paused: "menu" when GSI showed the menu or chat input in it, else "no_spray".
coach.rmladder.score marks them first, and coach.rmgun.credit then credits only the active
minutes on the ladder: credited = active and on the ladder; off_ladder_min counts active
minutes only, paused_min the rest.
"""
from __future__ import annotations

from coach import rmladder as R

HOLD_S = 1.0   # 829 of his 830 logged sprays (5+ bullets) were held 1 s or more (idea 1797797687-2)
RIFLES = {g for g, _ in R.GUNS} | {"famas", "galilar", "aug", "sg556"}
MENU = ("menu", "textinput")


def _samples() -> list[dict]:
    """The running session's GSI samples (coach.practice)."""
    from coach import practice
    return practice._samples()


samples = _samples  # tests: none of his


def acts(ss: list[dict]) -> list[tuple[float, str]]:
    """(t, activity) of every sample that has one, in time order."""
    return sorted((float(s["t"]), str(s["activity"])) for s in ss if s.get("activity") and "t" in s)


def act_at(ac: list[tuple[float, str]], t: float) -> str:
    a = "playing"
    for at, x in ac:
        if at > t:
            break
        a = x
    return a


def mark(ev: dict, evs: list[tuple[float, str, str]], wins: list[tuple[float, float]],
         ss: list[dict] | None = None) -> set[int]:
    """The active minutes of the input minutes on the map; sets active_min, paused_min,
    paused_by {"menu": n, "no_spray": n} and redoes ok_time and verified."""
    ac = acts(samples() if ss is None else ss)
    inside = [(t, k, c) for t, k, c in evs if any(a <= t <= b for a, b in wins)]
    mins = {int(t // 60) for t, _, _ in inside}
    spray: set[int] = set()
    for a, b in R.holds([x for x in inside if x[1] in ("b+", "b-")]):
        g = R.gun_at(ev.get("guns_t") or [], a)
        if b - a >= HOLD_S and (g is None or g in RIFLES) and act_at(ac, a) == "playing":
            spray |= set(range(int(a // 60), int(b // 60) + 1))
    act = mins & spray
    menu = {int(t // 60) for t, x in ac if x in MENU} | {m for m in mins if act_at(ac, m * 60) in MENU}
    paused = mins - act
    ev["active_min"], ev["paused_min"] = len(act), len(paused)
    ev["paused_by"] = {"menu": len(paused & menu), "no_spray": len(paused - menu)}
    redo(ev)
    return act


def redo(ev: dict) -> None:
    ev["ok_time"] = ev["active_min"] >= ev.get("need_min", 0)
    ev["verified"] = bool(ev.get("seen_map")) and ev["ok_time"] and bool(ev.get("ok_shots"))
