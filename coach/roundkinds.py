"""The questions a flagged death's kind asks (coach.matchflags), after its duel's (coach.roundguide).

The demo guides (csdb.gg, mapsense.gg, tapin.gg, boosteria.org): a positioning death is reviewed
by where his teammates were and how many angles saw him; a utility death by the grenades he
still held; an opening death by whether he had to take it; an economy one (coach.economy) by the
money: the team's buys, the gun he could have saved, what his killer had bought. Each question's "hint" is what the
data says, shown when he is "Not sure"; "jump" is the guide's stop that shows it.
"""
from __future__ import annotations

from coach import deathctx

ISOLATED_DIST = 1200        # as coach.deathkinds: no teammate within this, nobody can trade him
SIDE, BEHIND = 20.0, 135.0  # degrees off where he looked: the killer to his side, behind him
POSITIONING = {"alone", "crossfire", "flank", "caught", "spot"}


def _mates(flag: dict, at: int) -> dict:
    """Where his nearest teammate was; without the flag's number (an old report) his own call."""
    if "mate_dist" not in flag:
        return {"q": "Traded?", "options": ["Late", "Far", "Elsewhere"], "answer": None,
                "why": "", "hint": "", "jump": 0}
    d = flag["mate_dist"]
    if "mate_saw" not in flag:  # a report from before the sight was read: the distance alone
        return {"q": "Teammate?", "options": ["Close", "Far", "Clutch"],
            "answer": 2 if d is None else 1 if d > ISOLATED_DIST else 0,
            "why": "🤝 ✗" if d is None else f"🤝 {d}u",
            "hint": "Clutch: 🤝 ✗" if d is None
            else f"Trade: {d}u {'>' if d > ISOLATED_DIST else '≤'} {ISOLATED_DIST}u",
            "jump": at}
    saw = flag["mate_saw"]
    answer = 3 if d is None else 0 if saw is not None else 2 if d > ISOLATED_DIST else 1
    when = "" if saw is None else f"{saw:+.1f}s"  # from his death
    seen = f"👁 {when}" if saw is not None else f"👁 ✗ (−{deathctx.SIGHT_BEFORE_S:.0f}…+{deathctx.SIGHT_AFTER_S:.0f}s)"
    return {"q": "Traded?", "options": ["Yes", "Unseen", "Far", "Clutch"],
        "answer": answer,
        "why": [f"👁 {when}", f"🤝 {d}u · 👁 ✗", f"🤝 {d}u", "🤝 ✗"][answer],
        "hint": "Clutch: 🤝 ✗" if d is None else f"🤝 {d}u · {seen}",
        "jump": at}


def _angles(flag: dict, f: dict | None, at: int) -> list[dict]:
    out = []
    seen = flag.get("seen_by") or 0
    if seen:
        out.append({"q": "Watchers?", "options": ["1", "2+"],
                    "answer": 0 if seen == 1 else 1, "why": f"👁 {seen}", "jump": at,
                    "hint": f"👁 {seen} → 🫵"})
    if flag.get("kind") == "flank" and f and f["off"] is not None:
        off = f["off"]
        out.append({"q": "Angle?", "options": ["Front", "Side", "Behind"],
                    "answer": 0 if off < SIDE else 1 if off < BEHIND else 2, "why": f"{off:.0f}°",
                    "hint": f"☠ {off:.0f}° ↔ ⌖", "jump": 1})
    return out


def _utility(flag: dict, facts: dict) -> list[dict]:
    held, thrown = flag.get("held") or [], facts.get("nades") or []
    return [{"q": "Nades?", "options": ["0", "1", "2+"],
             "answer": min(len(held), 2), "why": ", ".join(held) or "✗",
             "hint": f"✋ {', '.join(held) or '✗'} · ➚ {', '.join(thrown) or '✗'}", "jump": 0},
            {"q": "Needed?", "options": ["Flash", "Smoke", "Molly", "None"],
             "answer": None, "why": "", "jump": 0, "hint": f"✋ {', '.join(held) or '✗'}"}]


def ask(flag: dict, f: dict | None, facts: dict, questions: list[dict], at: int) -> None:
    """Add the questions of `flag`'s kind; `f`: its duel's numbers (coach.duelmath.facts), `at`: the
    guide's last stop."""
    kind = flag.get("kind")
    if kind in POSITIONING:
        questions += [_mates(flag, 0), *_angles(flag, f, at)]
    if kind == "utility":
        questions += _utility(flag, facts)
    if kind == "spot":
        questions.append({"q": "Change?", "options": ["Angle", "Flash", "Wait", "Skip"], "answer": None,
            "why": "", "hint": f"{flag.get('why')}", "jump": 0})
    if kind in ("save", "anti_eco"):
        questions += _economy(kind, flag.get("eco") or {})
    if kind == "opening" or "opening" in str(flag.get("why")):
        mate = flag.get("mate_dist")
        seen = "" if "mate_saw" not in flag else " · 👁 ✗" if flag["mate_saw"] is None else " · 👁 ✓"
        questions.append({"q": "Entry?", "options": ["Yes", "Wait"], "answer": None, "why": "",
            "hint": "First ☠: 4v5" + (f" · 🤝 {mate}u" if mate is not None else "") + seen, "jump": 0})
    elif kind not in POSITIONING:
        questions.append(_mates(flag, 0))


ROUND = {"buy_alone", "save_alone", "no_drop"}   # coach.economy: a round's buy, not a death


def _team(eco: dict) -> str:
    return ", ".join(f"${b}" for b, _ in eco.get("mates") or []) or "none"


def _alive(eco: dict) -> list[dict]:
    us, them = ((eco.get("alive") or [None, None]) + [None, None])[:2]
    if us is None or them is None:
        return []
    us += 1
    return [{"q": "Alive?", "options": ["More", "Even", "Fewer"],
             "answer": 0 if us > them else 2 if them - us >= 2 else 1, "why": f"{us} v {them}", "jump": 0,
             "hint": f"{us} v {them} · ${eco.get('gear')}"}]


def _economy(kind: str, eco: dict) -> list[dict]:
    """The questions of a death kind of coach.economy."""
    nxt = eco.get("next_start")
    if kind == "save":
        return [*_alive(eco), {"q": "Save?", "options": ["Yes", "Forced"], "answer": None, "why": "",
            "hint": f"Lost: ${eco.get('gear')}" + (f" → ${nxt} (🔫 $3700)" if nxt is not None else ""),
            "jump": 0}]
    kb, gear = eco.get("killer_buy"), eco.get("gear")
    return [{"q": "Buy? ☠", "options": ["Full", "Force", "Eco"],
             "answer": 2 if (kb or 0) < 1500 else 1, "why": f"${kb}", "jump": 0,
             "hint": f"☠ ${kb} · 🫵 ${gear}"},
            {"q": "Edge?", "options": ["Range", "Alone", "Peek"], "answer": None,
             "why": "", "jump": 0, "hint": "Eco → 📏↓ · 🤝✗"}]


def buy(flag: dict) -> dict:
    """The guide of a round whose buy broke from the team's: the buy, then what came of it."""
    k, eco = flag.get("kind"), flag.get("eco") or {}
    t = int(flag.get("death_tick") or 0)
    jumps = [{"label": "Buy ⇥", "cmd": f"demo_gototick {t - 18 * 64}; demo_pause", "t": -18.0},
             {"label": "Loadouts", "cmd": f"demo_gototick {t}; demo_pause", "t": 0.0}]
    team, start, left = _team(eco), eco.get("start"), eco.get("left")
    q = [{"q": "Team?", "options": ["Full", "Mix", "Save"],
          "answer": 2 if k == "buy_alone" else 0 if k == "save_alone" else 1,
          "why": f"🤝 {team}", "jump": 1, "hint": f"🤝 {team}"}]
    if k == "buy_alone":
        q.append({"q": "Why?", "options": ["Uncalled", "Money", "Force"],
                  "answer": None, "why": "", "jump": 0,
                  "hint": f"Save: ${eco.get('spent')}/${start} → 🔫 ⟳"})
    elif k == "save_alone":
        q.append({"q": "Buyable?", "options": ["Full", "Force", "No"], "answer": 0,
                  "why": f"${start}", "jump": 0, "hint": f"${start} · 🔫 $3700"})
    else:
        q.append({"q": "Drop?", "options": ["Yes", "Broke"], "answer": 0,
                  "why": f"${left}", "jump": 1,
                  "hint": f"Kept ${left} · 🤝 " + ", ".join(f"${s}" for _, s in eco.get("mates") or [])})
    return {"jumps": jumps, "facts": {"buy": eco.get("buy"), "start": start, "spent": eco.get("spent"), "left": left,
                                      "team": [b for b, _ in eco.get("mates") or []]}, "questions": q}
