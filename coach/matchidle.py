"""A match idle on its map (review 1798138088: an auto match, 10.6 min on Dust2 with 0 active minutes and 0 shots,
was saved as "dropped" and got a full Claude review with nothing to read).

kind(): the why of a "dropped" match (coach.history.record) with MIN_MAP or more minutes on its map, 0 active minutes
and 0 shots:
  "no_input"    evidence "recorder" is "ok" or "silent": the key recorder ran, so nobody played
  "no_key_log"  "recorder" is "down" or not known, or the game shows play all the same (played(): input that never
                reached the recorder, as over Remote Play): he may have played it, nothing was recorded
Neither is in coach.review._short: no failed session of his, so no "Shorten the block".

line(): what its review says instead of Claude (coach.reviewgate.skip, written by coach.sessionreview.queue); None: it
is reviewed. An idle one always gets the line. A "no_key_log" one gets it only with nothing to read: not played() and no
video of its own.
"""
from __future__ import annotations

NO_INPUT, NO_KEY_LOG = "no_input", "no_key_log"
MIN_MAP = 3.0  # minutes on the map: a shorter one stays "dropped"
RAN = ("ok", "silent")  # evidence "recorder": the key recorder was running
# what a player who presses nothing holds (the real row's hands went C4, Glock, C4: the game drops the bomb for him)
START = {"weapon_c4", "weapon_glock", "weapon_hkp2000", "weapon_usp_silencer"}


def played(ev: dict) -> bool:
    """The game's own state shows play: a kill, or a weapon he took or drew."""
    return bool(ev.get("kills")) or any(g not in START for _, g in ev.get("guns_t") or [])


def kind(drill: object, ev: dict | None) -> str | None:
    """A dropped match's why when no input came on its map (None: not one)."""
    ev = ev or {}
    if drill != "match" or not ev.get("seen_map") or (ev.get("on_map_min") or 0) < MIN_MAP \
            or ev.get("active_min") != 0 or ev.get("shots") != 0:
        return None
    return NO_INPUT if ev.get("recorder") in RAN and not played(ev) else NO_KEY_LOG


def readable(rec: dict) -> bool:
    """A match without a key log has something to review: play (played()), or its own video."""
    from coach import sessionreview  # late: it imports reviewgate, which imports this module
    if played(rec.get("evidence") or {}):
        return True
    mkv = sessionreview.find_video(rec)
    return mkv is not None and mkv.stem.endswith("_match")


def line(rec: dict | None) -> str | None:
    """The fixed line in place of a Claude review (None: Claude reviews it, or it is no idle match)."""
    why = (rec or {}).get("why")
    if not rec or why not in (NO_INPUT, NO_KEY_LOG) or (why == NO_KEY_LOG and readable(rec)):
        return None
    mins = f"{(rec.get('evidence') or {}).get('on_map_min') or 0:.1f} min"
    return f"Idle match: {mins}, no input" if why == NO_INPUT else f"Match: {mins}, no key log and nothing else to review"
