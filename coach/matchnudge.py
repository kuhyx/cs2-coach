"""Told once when he is idle in a live match (review 1798138088: an auto match ran 633 s on Dust2 without one key,
click or mouse move, and nothing said so).

coach.matchfocus watches a ▶ match until its map; this watches every match session, his own (auto) and a ▶ one, on
the map. Each tick (coach.practice._tick) tells him once per idle stretch, with a sound: "You're idle in a live match".
Only that: nothing goes on the game's screen, and the match is never left for him.

An idle stretch is IDLE_S (60 s) or more without any input while he could play: his own player alive, the map's phase
and the round's phase both "live". Dead, spectating, warmup, freeze time (a timeout too), the end of a round and
halftime do not count, nor do they end the stretch: only an input does.

No input is no proof while the key recorder may be off, so then nothing is told or counted. It ran when evidence
"recorder" is in RAN; without that key, when a key log covers the session ("inputs").

evidence() puts "idle_s", the seconds of all his idle stretches, on the history row's evidence (no key: the recorder
was off, or nobody knows). It is worked out from the key log and the GSI samples each time, so a coach restart loses none of it.
"""
from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path

from coach import dmblock, dmwarn
from coach.session_math import on_target, windows

IDLE_S = 60  # s without input, alive in a live round: idle
RAN = ("ok", "silent")  # evidence "recorder": the key recorder was running
HEAD, BODY = "You're idle in a live match", f"No key, click or mouse move for {IDLE_S} s"
SOUND = Path("/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga")
Span = tuple[float, float]
Event = tuple[float, str, str]


def watch(a: dict, events: Iterable[Event], now: float, quiet: list[Span]) -> Iterable[Event]:
    """The key log's events, passed on as they are (it is long: read once a tick). For a match, each span of IDLE_S or
    more without one goes to `quiet`: from the session's start or the event before it to the next event, or to now."""
    return _gaps(events, a["started"], now, quiet) if a.get("drill") == "match" else events


def _gaps(events: Iterable[Event], last: float, now: float, quiet: list[Span]) -> Iterator[Event]:
    for e in events:
        if e[0] - last >= IDLE_S:
            quiet.append((last, e[0]))
        last = max(last, e[0])
        yield e
    if now - last >= IDLE_S:
        quiet.append((last, now))


def sample(body: dict) -> dict:
    """What this check needs of a GSI post beside coach.session_math.gsi_sample: the round's phase (freezetime, live, over)."""
    return {"round": (body.get("round") or {}).get("phase")}


def playing(a: dict, s: dict) -> bool:
    """He could play at this GSI sample. Dead, he watches another player: "me" is false, or his own health is 0."""
    return on_target(a, s) and bool(s.get("me")) and (s.get("hp") or 0) > 0 \
        and s.get("phase") == "live" and s.get("round") in (None, "live")


def ran(ev: dict) -> bool:
    """The key recorder is known to run."""
    return ev["recorder"] in RAN if "recorder" in ev else bool(ev.get("inputs"))


def evidence(a: dict, ev: dict, samples: list[dict], quiet: list[Span], now: float) -> dict:
    """"idle_s", and "idle_since": when the idle stretch he is in began (None: he is in none, or not playing now)."""
    if a.get("drill") != "match" or not ran(ev):
        return {}
    live = windows(a, [s if playing(a, s) else {"t": s["t"]} for s in samples], now)  # the rest: as off the map
    total, since = 0.0, None
    for lo, hi in quiet:
        if (idle := sum(max(0.0, min(hi, y) - max(lo, x)) for x, y in live)) >= IDLE_S:
            total += idle
            since = lo if hi == now and ev.get("gsi") and playing(a, samples[-1]) else None
    return {"idle_s": round(total), "idle_since": since}


def check(a: dict, ev: dict) -> None:
    """Each tick (evidence() leaves "idle_since" out for all but a match): tell him, once per idle stretch."""
    if (since := ev.get("idle_since")) and since != a.get("idle_told"):
        from coach import practice as P
        a["idle_told"] = since
        P._save_active(a)  # before telling: never twice, whatever fails next
        dmblock._send(HEAD, BODY)
        dmwarn._play(SOUND)
