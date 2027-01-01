"""Rule deathmatch: "SPRAY 6" on the strip while a held mouse1 reaches its 6th bullet, then "SPRAY 14" when it
comes up (review 1798640852: sprays were the one rule he broke, 17 of 151 bursts, and the strip knows only
first shots, so a 15-bullet hold after a clean stop stayed green. Review 1798833068: said only at the
release, it came after the bullets were gone).

While the button is still down (held(), the strip's 50 ms loop), once it has been SPRAY_MS: the line, and one
short sound (not the moving bell) if the session is still running, once a hold. Only alive with the same
gun since the press, no reload before the 6th bullet, CS2 in front on the map. The release's count replaces it.

What a spray is comes from the score (coach.dmbursts.spray): a gun that fires while held, SPRAY_MS or
more, and only a press made while alive. The gun is the one in his last own GSI post before the press,
as dmbursts.holds takes it, so a post read late but older than the press still counts. A post with no gun
(mid switch) keeps the gun. No gun known yet: nothing shows.

The number is the bullets the hold can have fired (dmbursts.bullets), never more than the rounds that
post had in the magazine; none in it: nothing shows. The count stops (the hold stays a spray, as in the
score) at the first post that has him dead or with another gun in hand, and at the reload key. A post
comes up to 0.5 s after the fact, so those counts can be a few high.

The line stands until his next first shot, and no longer than its DM session (st["session"], where the
strip keeps one: a new session drops "shot_at", which must not bring an old spray back).
tools/dmstrip.py ranks it under the wrong gun and SLUMP.
Light imports only: the strip runs on the system Python.
"""
from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import NamedTuple

from coach import dmbursts, dmwarn

SOUND = Path("/usr/share/sounds/freedesktop/stereo/message.oga")  # 0.31 s: not dmrun's bell


class Post(NamedTuple):
    t: float
    gun: str | None
    ammo: int | None  # rounds in that gun's magazine
    dead: bool


class Hold:
    """His mouse1 hold and the GSI posts around it."""

    def __init__(self) -> None:
        self.posts: deque[Post] = deque(maxlen=60)  # 6 s or more: longer than any magazine
        self.down: tuple[int, float] | None = None  # the press: (X time ms, unix time)
        self.reload: int | None = None  # X time ms of the reload key in this hold
        self.told = False  # this hold's spray was said while still down

    def post(self, smp: dict) -> None:
        """The newest post (may be one already seen)."""
        if self.posts and smp["t"] == self.posts[-1].t:
            return
        gun, ammo = (self.posts[-1].gun, self.posts[-1].ammo) if self.posts else (None, None)
        me = smp.get("me") is not False
        if me and smp.get("gun"):
            gun, ammo = smp["gun"], smp.get("ammo") if isinstance(smp.get("ammo"), int) else None
        self.posts.append(Post(smp["t"], gun, ammo, not me or smp.get("hp") == 0))

    def key(self, ev: tuple[int, str, str], now: float) -> int | None:
        """One key or button; the release of a spray returns its bullets."""
        t, kind, code = ev
        if (kind, code) == ("b+", "1"):
            self.down, self.reload, self.told = (t, now), None, False
        elif (kind, code) == ("k+", "r") and self.down and self.reload is None:
            self.reload = t
        elif (kind, code) == ("b-", "1") and self.down:
            (at, wall), self.down = self.down, None
            return self.fired(wall, t - at, None if self.reload is None else self.reload - at)
        return None

    def over(self, now: float) -> int | None:
        """The bullets the still open hold has reached once it is a spray, the first time only; None
        before that, after a death or a gun change in it, and when he reloaded first."""
        if self.told or not self.down:
            return None
        at, wall = self.down
        if 1000 * (now - wall) < dmbursts.SPRAY_MS or (self.reload is not None and self.reload - at < dmbursts.SPRAY_MS):
            return None
        before = next((p for p in reversed(self.posts) if p.t <= wall), None)
        n = self.fired(wall, dmbursts.SPRAY_MS, None)
        if not n or any(p.t > wall and (p.dead or p.gun != before.gun) for p in self.posts):
            return None
        self.told = True
        return n

    def fired(self, wall: float, hold_ms: int, reload_ms: int | None) -> int | None:
        """The bullets of a hold begun at `wall`; None when the score would call it no spray, the gun
        is not known or the magazine was empty."""
        before = next((p for p in reversed(self.posts) if p.t <= wall), None)
        if not before or before.dead or not before.gun or not dmbursts.spray(before.gun, hold_ms):
            return None
        end = next((round(1000 * (p.t - wall)) for p in self.posts
                    if p.t > wall and (p.dead or p.gun != before.gun)), hold_ms)
        n = dmbursts.bullets(before.gun, min(hold_ms, end, hold_ms if reload_ms is None else reload_ms))
        return (n if before.ammo is None else min(n, before.ammo)) or None


def see(st: dict, smp: dict) -> None:
    """The strip's side: the newest GSI post."""
    (st.get("hold") or st.setdefault("hold", Hold())).post(smp)


def heard(st: dict, ev: tuple[int, str, str], now: float) -> None:
    """The strip's side: one key or button, CS2 in front; a spray's release sets st["spray"]. Off the
    map (st["on"]) a hold is dropped, so its release cannot end a later one."""
    if not (hold := st.get("hold")):
        return  # no GSI post yet: no gun known
    if not st.get("on"):
        hold.down = None
        return
    told = hold.told and ev[1:] == ("b-", "1")
    if n := hold.key(ev, now):
        st["spray"] = (now, n, st.get("session"))
    elif told:
        st.pop("spray", None)  # the key log's own times say it came up before the 6th bullet


def held(st: dict, now: float) -> None:
    """The strip's side, between keys: the open hold turned into a spray (see the module's head)."""
    if not (hold := st.get("hold")):
        return
    if not st.get("on") or st.get("away"):
        hold.down = None  # its release is not heard there
    elif n := hold.over(now):
        st["spray"] = (now, n, st.get("session"))
        if st.get("started"):  # none once the session is scored, as the bell
            dmwarn._play(SOUND)


def strip(st: dict) -> str | None:
    """"SPRAY 14" while the spray is this session's and newer than his last first shot, else None."""
    spray = st.get("spray")
    return f"SPRAY {spray[1]}" if spray and spray[0] > st.get("shot_at", 0) and spray[2] == st.get("session") else None
