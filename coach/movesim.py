"""His ground speed from his keys alone (kuhy, 2026-12-21: "fix all of them, make the test hold up
100% to what demo has": the key log's "a move key is held" called a shot moving that the demo's speed
said was not, 38 of 79 in his competitive demos, since a held key takes ~0.1 s to get past it).

Source movement replayed from the keys as they come (coach.inputlive): sv_accelerate 5.5 toward the
wished direction, sv_friction 5.2 (stopspeed 80) on the ground, a jump 0.7 s of air (no friction, 30 u/s
wished), Shift 0.52 and Ctrl 0.34 of the top speed. Against his three competitive demos' first shots
it names moving (over 34 % of a rifle's top speed) right for 103 of 115 (the old key rule: 57 of 96);
what it cannot see (a wall under a held key, a ladder, a push) is the rest.

Walls were tried (kuhy, 2026-12-21: "the map is out there"): de_mirage's and de_dust2's world_physics
triangles (Source2Viewer-CLI from his install) put under a replay that starts at the demo's true position,
speed and yaw (his floor under his demo positions within 2 u for 97 %), with the mouse's yaw: 99 of 116 first
shots right without walls and 100-101 with them 0.7-1.5 s after the start, 96 with them at 3 s (a 20 u drift
stops him at a corner the demo walked past). GSI sends no position of his own, so live the start is unknown
and walls do worse: started at a wrong place (his speed and yaw right) 92 of 116 at 1.5 s and 83 at 3 s, against 99 and 100 without walls. Not shipped. Yaw from the mouse alone: 102 of 115 either way."""
from __future__ import annotations

import math

TOP = 215.0           # u/s: a rifle's (the strip does not know the weapon; a pistol's 240 scores the same)
MOVING = TOP * 0.34   # u/s: over this a shot is "moving" (coach.duelmath.MOVING_FRACTION)
ACCEL, FRICTION, STOP = 5.5, 5.2, 80.0
STEP_MS = 4.0
JUMP_MS = 700
SLOW = {"Shift_L": 0.52, "Control_L": 0.34}


class Speed:
    """feed() each (X time ms, kind, code) in order; speed(t) is u/s at t ms, before that moment's own key."""

    def __init__(self) -> None:
        self.down: set[str] = set()
        self.mods: set[str] = set()
        self.vx = self.vy = 0.0
        self.t: float | None = None
        self.air_until = -1.0
        self.top = TOP  # the held gun's (Live.context)
        self.dead = False  # dead: no speed whatever keys are down

    def speed(self, t: float) -> float:
        """Step to t ms (whole 4 ms steps; at rest with no key: straight to t)."""
        if self.t is None or self.dead:
            self.t = t
            self.vx = self.vy = 0.0
        while self.t + STEP_MS <= t:
            if not (self.vx or self.vy or self.down):
                self.t = t
                break
            self._step(self.t < self.air_until)
            self.t += STEP_MS
        return math.hypot(self.vx, self.vy)

    def feed(self, t: float, kind: str, code: str) -> None:
        self.speed(t)
        if kind == "k+":
            if code in "wasd" and len(code) == 1:
                self.down.add(code)
            elif code in SLOW:
                self.mods.add(code)
            elif code == "space":
                self.air_until = t + JUMP_MS
        elif kind == "k-":
            self.down.discard(code)
            self.mods.discard(code)

    def _step(self, air: bool) -> None:
        dt = STEP_MS / 1000
        sp = math.hypot(self.vx, self.vy)
        if sp and not air:
            keep = max(sp - max(sp, STOP) * FRICTION * dt, 0) / sp
            self.vx, self.vy = self.vx * keep, self.vy * keep
        fx, fy = ("w" in self.down) - ("s" in self.down), ("d" in self.down) - ("a" in self.down)
        if fx or fy:
            top = self.top * min((SLOW[m] for m in self.mods), default=1.0)
            n = math.hypot(fx, fy)
            wx, wy = fx / n, fy / n
            add = (min(top, 30.0) if air else top) - (self.vx * wx + self.vy * wy)
            if add > 0:
                a = min(ACCEL * dt * max(top, STOP), add)  # never under what friction takes at stopspeed: a crouched player still moves
                self.vx, self.vy = self.vx + a * wx, self.vy + a * wy
