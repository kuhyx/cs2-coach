"""Rule deathmatch: his first shots for the score, named as the strip names them (review 1797840757:
the strip judged by replayed speed while the score, moving %, counted kills, bell and fault cue kept
the key-only rule, a release within 80 ms moving, so a ✓ on screen could lose its kill in the score).

coach.dmlast.Live replays his keys (coach.movesim) from LEAD_S before the session, with his gun and health
from the GSI samples as they come (Live.context: the gun's top speed, 34 % of it moving; a post about
someone else keeps his own gun). Dead (coach.dmdead spans) he has no speed and a click is no first shot,
counted as "dead_clicks". Alive with a knife, grenade, C4 or medi-shot in hand (Live.idle), a click is no
shot at all; one on an empty magazine neither, counted as "empty_clicks" (coach.dmempty).
A first shot just before the death post counts only when it fired (coach.dmlate). Every later press of an engagement is named too, on the move or not ("follow_ups",
"follow_moving_pct", coach.dmfollow: info only). A first shot over 34 % is moving, a release still sliding
included, and counts as "moving_held" (by the keys alone he moves: one is down) or "moving_early" (they say
counter or release, still too fast: coach.dmfault, which splits these into after a tap and after letting
go, "early_t" naming each for the review's stills); in the air with neither, as neither. "speed_t" gives the stills
each first shot's replayed u/s and its gun's limit (idea 1798833806-1). A stopped one keeps the key log's name, counter, release or still, and its stop to shot ms. Only
first shots inside the windows count, none in a no-shot drill's (coach.inputs.no_shot_windows). first()
gives analyze_log_window's keys over them (coach.dmdrill.judge); of() the same for a recorded session
(coach.sessionreview), his gun changes and dead spans from its record."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from coach import dmaway, dmdead, dmempty, dmfault, dmfollow, dmlast, dmlate, dmmedi, inputs
from coach.dmdead import Span
from coach.duelmath import MOVING_FRACTION

LEAD_S = 5.0  # of keys before the first window, for his speed at its first shot


class Judged(dmlast.Live):
    """Live that also keeps what only the score needs: dead clicks, follow-up taps, late clicks and limits."""

    def __init__(self) -> None:
        super().__init__()
        self.gone: list[int] = []  # his clicks while dead that would have been first shots
        self.blanks: list[int] = []  # his clicks on an empty magazine (coach.dmempty)
        self.follow: list[tuple[int, bool]] = []  # each later press of an engagement, alive: on the move
        self.late: list[list] = []  # [ms, verdict, class] of each first shot just before a death (coach.dmlate)
        self.limit: dict[float, int] = {}  # each first shot's moving limit, u/s, by the gun then in hand

    def classify(self, t: int) -> str:
        self.limit[t] = round(self.sim.top * MOVING_FRACTION)
        return super().classify(t)

    def feed(self, t: int, kind: str, code: str) -> str | None:
        press = kind == "b+" and code == "1" and not self.idle()
        later = press and t - self.shot <= self.GAP and not self.sim.dead  # a follow-up tap (coach.dmfollow)
        if press and t - self.shot > self.GAP and self.sim.dead:
            self.gone.append(t)
        if dmempty.click(self, kind, code):
            self.blanks.append(t)
        said = super().feed(t, kind, code)
        if later:
            self.follow.append((t, self.sim.speed(t) > self.sim.top * MOVING_FRACTION))
        return said

def replay(logs: list[Path], wins: list[tuple[float, float]], samples: list[dict], dead: list[Span] | None = None,
           late: tuple = ((), None), empty: list[int] | None = None) -> Judged:
    """The strip's replay over the session's keys, his gun from each of his own GSI samples on, dead in `dead`;
    `late`: coach.dmlate.drop's kill times and recorded verdicts; `empty`: a recorded session's
    clicks on an empty magazine (coach.dmempty: its samples have no ammo)."""
    gsi, gun = [], None
    for s in sorted(samples, key=lambda s: s["t"]):
        gun = s.get("gun") if s.get("me") else gun
        gsi.append((s["t"], gun, 0 if any(a <= s["t"] < b for a, b in dead or []) else None, s))
    live, i = Judged(), 0
    events = inputs.input_events(logs, min(w[0] for w in wins) - LEAD_S, max(w[1] for w in wins))
    for t, kind, code in dmmedi.without(events, samples):  # a medi-shot click its post names too late
        if kind == "m":  # the strip gets no mouse motion either (coach.inputlive)
            continue
        while i < len(gsi) and gsi[i][0] <= t:
            live.context(*gsi[i][1:3])
            dmempty.see(live, gsi[i][3])
            i += 1
        if empty:
            live.empty = round(t * 1000) in empty
        live.feed(round(t * 1000), kind, code)
    live.late = dmlate.drop(live, samples, dead or [], *late)
    return live


def first(logs: list[Path], wins: list[tuple[float, float]], samples: list[dict], shots: list[tuple[float, str]],
          stop_at: dict[float, int], moved_at: dict[float, str], dead: list[Span] | None = None, late: tuple = ((), None),
          empty: list[int] | None = None) -> dict:
    """analyze_log_window's shares for the score ({} with no first shot); `shots` gets each first shot's
    (unix time, class) in time order, `stop_at` a stopped one's ms, `moved_at` a moving one's key;
    "dead_clicks" counts his clicks inside the windows while dead (`dead`, coach.dmdead.spans), "late_t" the
    verdicts on those just before a death, "moving_range" the moving share with the unknown ones too
    (coach.dmlate; `late` as for replay())."""
    if not logs or not wins:
        return {}
    live, skip = replay(logs, wins, samples, dead, late, empty), inputs.no_shot_windows()
    stops: dict[str, list[int]] = {"counter": [], "release": []}
    keys, mine = {"ws": 0, "ad": 0}, []
    early: dict[float, str] = {}  # each early click's stop (coach.dmfault)
    why = {"moving_held": 0, "moving_early": 0}
    speeds: dict[float, tuple[int, int]] = {}  # (u/s, limit) at each
    for t, c in live.shots:
        u = t / 1000
        if not any(a <= u <= b for a, b in wins) or any(a <= u <= b for a, b in skip):
            continue
        mine.append((u, c))
        speeds[u] = live.speed[t], live.limit[t]
        if c == "moving":
            keys[k := live.moved[t]] += 1
            moved_at[u] = k
            why["moving_held"] += live.keyed[t] == "moving"
            why["moving_early"] += t in live.stop
            if t in live.stop:
                early[u] = live.keyed[t]
        if t in live.stop:  # a stop by the keys, moving or not by speed (a release still sliding counts here too)
            stop_at[u] = live.stop[t]
            stops[live.keyed[t]].append(live.stop[t])
    shots += mine
    if not (n := len(mine)):
        return {}
    counts = Counter(c for _, c in mine)
    moved = counts["counter"] + counts["release"] + counts["moving"]  # his stops from movement
    return {"first_shots": n, **{f"{k}_pct": round(100 * counts[k] / n, 1) for k in ("still", "moving", "counter", "release")},
            **dmempty.count(live.blanks, wins, skip),
            "counter_of_moving_stops_pct": round(100 * counts["counter"] / moved, 1) if moved else None,
            "dead_clicks": sum(any(a <= t / 1000 <= b for a, b in wins) for t in live.gone),
            **dmfollow.taps(live.follow, wins, skip), **dmlate.keep(live.late, mine, wins, skip),
            **inputs.by_key(keys, n), **why,
            **dmfault.split(early, stop_at, speeds, {u: live.steps[t] for u in early if (t := round(u * 1000)) in live.steps}),
            **inputs.medians(stops),
            "speed_t": [(u, *v) for u, v in speeds.items()]}


def of(rec: dict, logs: list[Path], wins: list[tuple[float, float]], firsts: list | None = None, stops: dict | None = None) -> dict | None:
    """The session review's DM first shots, as the score named them: the replay with the record's gun
    changes (evidence "guns_t"), kills ("kills_t") and dead spans (rules "dead_t", each end a post) and the score's
    "late_t" and "empty_t", its time out of CS2 cut as in the score (coach.dmaway); None with no first shot."""
    dead, wins = dmdead.of(rec) or [], dmaway.cut(wins, dmaway.of(rec))
    samples = [{"t": t, "me": True, "gun": g} for t, g in (rec.get("evidence") or {}).get("guns_t") or []]
    samples += [{"t": t} for span in dead for t in span]  # no "me": his gun stays
    ev = rec.get("evidence") or {}
    late = (ev.get("kills_t") or [], (ev.get("rules") or {}).get("late_t"))
    return first(logs, wins, samples, [] if firsts is None else firsts, {} if stops is None else stops, {}, dead, late,
                 empty=(ev.get("rules") or {}).get("empty_t")) or None
