"""His last few first shots in a Deathmatch, for the strip over CS2 (kuhy, 2026-12-21: "its hard for
me to get anything useful out of it, I propose it holding: last 5 shots while moving percentage and
the last one unit speed, whether I was moving while shooting or not").

The coach reads his key log, not the game's velocity (Valve's servers send none), so his speed at the
shot is coach.movesim's replay of his keys, and the last shot is named by it: moving (over 34 % of a
rifle's top speed), or not and then how he got there: still, counter-strafed or let go N ms before
(kuhy, 2026-12-21: "fix all of them, make the test hold up 100% to what demo has": a held key alone
called 38 of 79 "moving" shots right that his demos' speed said were not).

An early click (moving by speed, stopping by his keys) can also be no late stop at all but a small step from
standing just before it (idea 1798833806-0), whose fix is not to step: `steps` keeps those, the press under
STEP ms before the click, begun with no other move key down. A counter-tap pressed just after letting go
also begins with none down (168 of 170 such after-a-tap clicks in his DMs), so a press within COUNTER of its
opposite's release is no step."""
from __future__ import annotations

from coach import countertap, dmboard
from coach.duelmath import MAX_SPEED, MOVING_FRACTION
from coach.movesim import TOP, Speed

N = 5  # his last first shots the share is over
HOW = {"counter": "after a tap", "release": "after letting go"}  # an early click (coach.dmfault): its stop
# in his hands, a click is no shot (review 1798637763: a medi-shot click was the only "moving" one); the zeus is one
NOT_SHOTS = ("knife", "bayonet", "grenade", "flashbang", "molotov", "decoy", "c4", "healthshot")


class Live:
    """His first shots as his keys and buttons arrive (coach.inputlive), no log between: feed() each
    (X time ms, kind, code) and a first shot returns the strip's sentence at once. A first shot is a
    click 500 ms after the last, him alive, a gun with rounds in hand, no scoreboard cursor (idle()); "moving" when his replayed speed (coach.movesim) is over 34 % of his gun's top speed,
    else as coach.inputs.analyze_log names how he stood: a counter-strafe when the opposite key was
    tapped within 120 ms of the release (its key may still be down, or his click late: coach.countertap),
    "release" for a let-go stop, "still" for neither."""
    MOVE = {"w": "s", "s": "w", "a": "d", "d": "a"}
    GAP, RECENT, COUNTER, SLIDE, STEP = 500, 300, 120, 80, 200

    def __init__(self) -> None:
        self.down: dict[str, int] = {}
        self.released: dict[str, int] = {}
        self.pressed: dict[str, int] = {}
        self.stepped: int | None = None  # the last move press, when it began a step from standing
        self.steps: dict[int, int] = {}  # each such early click's press to click ms
        self.shot = -10**9
        self.shots: list[tuple[float, str]] = []
        self.moved: dict[float, str] = {}
        self.stop: dict[float, int] = {}
        self.keyed: dict[float, str] = {}  # each first shot's key-log name, how he stopped (by_keys)
        self.speed: dict[float, int] = {}
        self.sim = Speed()
        self.board = dmboard.Board()
        self.gun: str | None = None  # in his hands (context)
        self.empty = False  # its magazine is at 0 (coach.dmempty.see)
        self.last: dict | None = None  # the last first shot's last_shots(), for detail() on his console
        self.rule: str | None = "tap"  # the DM rule (coach.dmrule), for slid(): tools/dmstrip sets it from the coach

    def feed(self, t: int, kind: str, code: str) -> str | None:
        self.sim.feed(t, kind, code)
        self.board.feed(kind, code)
        if kind == "k+" and code in self.MOVE:
            if code not in self.down:
                tap = t - self.released.get(self.MOVE[code], -10**9) <= self.COUNTER
                self.stepped = None if self.down or tap else t
            self.down[code] = self.pressed[code] = t
        elif kind == "k-" and code in self.MOVE:
            self.down.pop(code, None)
            self.released[code] = t
        elif kind == "b+" and code == "1" and not self.idle():
            first, self.shot = t - self.shot > self.GAP, t
            if first and not self.sim.dead:  # dead, a click fires nothing (coach.dmdead)
                self.shots.append((t, self.classify(t)))
                self.last = last_shots(self.shots, self.moved, self.stop, self.speed, self.keyed)
                if t in self.steps:  # for detail(): his console only
                    self.last["steps"], self.last["last"]["step"] = len(self.steps), self.steps[t]
                return say(self.last, self.rule)
        return None

    def idle(self) -> bool:
        """A click now is no shot at all: on the scoreboard's cursor (coach.dmboard), or alive with a knife,
        grenade, C4, medi-shot or an empty magazine (coach.dmempty) in hand (dead, the gun says nothing: a dead
        click, coach.dmdead)."""
        return self.board.cursor or not self.sim.dead and (self.empty or any(x in (self.gun or "") for x in NOT_SHOTS))

    def classify(self, t: int) -> str:
        self.speed[t] = round(sp := self.sim.speed(t))
        self.keyed[t] = c = self.by_keys(t)
        if sp > self.sim.top * MOVING_FRACTION:
            touched = {**self.released, **self.pressed, **{k: t for k in self.down}}
            held_ad = {"a", "d"} & set(self.down)  # a diagonal W+A is A/D: it needs the strafe's counter-tap too
            self.moved[t] = "ad" if held_ad or max(touched, key=touched.__getitem__, default="w") in "ad" else "ws"
            if t in self.stop and self.stepped is not None and t - self.stepped < self.STEP:
                self.steps[t] = t - self.stepped
            return "moving"
        return "still" if c == "moving" else c

    def context(self, gun: str | None, hp: int | None) -> None:
        """What the keys cannot say (GSI, coach.dmqueue.gun_hp): the gun's top speed sets how fast
        he gets and how fast is "moving" (34 % of it); dead, he does not move whatever he holds.
        The gun's name also says whether a click shoots at all (idle())."""
        self.gun = gun
        self.sim.top = MAX_SPEED.get(gun.removeprefix("weapon_"), 230) if gun else TOP
        self.sim.dead = hp == 0

    def by_keys(self, t: int) -> str:
        tapped = countertap.tap(t, self.down, self.pressed, self.released)
        if [k for k in self.down if self.MOVE[k] not in self.down]:
            if tapped:  # the counter key still down: its stop is timed from the tap
                self.stop[t] = t - self.pressed[tapped]
            return "counter" if tapped else "moving"
        if not (recent := [k for k, r in self.released.items() if t - r <= self.RECENT]):
            return "still"
        pairs = [k for k in recent if self.MOVE[k] in self.pressed and abs(self.pressed[self.MOVE[k]] - self.released[k]) <= self.COUNTER]
        if pairs:
            self.stop[t] = t - self.released.get(self.MOVE[pairs[0]], self.released[pairs[0]])
            return "counter"
        self.stop[t] = t - self.released[max(recent, key=self.released.__getitem__)]
        return "counter" if tapped else "release"


def replay(events) -> list[tuple[float, str]]:
    """(unix time, class) of every first shot in `events` ((unix time, kind, code), coach.inputs.input_events)
    as the strip named it: the replay of the keys starts at the first event, so give it a few seconds first."""
    live = Live()
    for t, kind, code in events:
        live.feed(t * 1000, kind, code)
    return [(t / 1000, c) for t, c in live.shots]


def last_shots(shots: list[tuple[float, str]], moved: dict[float, str], stop_at: dict[float, int],
               speed: dict[float, int] | None = None, keyed: dict[float, str] | None = None) -> dict | None:
    """{"n", "moving_pct", "last": {"class", "key", "ms", "speed", "how": keyed's, by_keys' name}} over his last N first shots ((unix time,
    class) in time order; `moved`: a moving one's key, "ad" or "ws"; `stop_at`: a stopped one's ms
    from its stop to the shot; `speed`: u/s at each), None: no first shot yet."""
    if not shots:
        return None
    last = shots[-N:]
    u, c = last[-1]
    return {"n": len(last), "moving_pct": round(100 * sum(k == "moving" for _, k in last) / len(last), 1),
            "last": {"class": c, "key": moved.get(u), "ms": stop_at.get(u), "speed": (speed or {}).get(u), "how": (keyed or {}).get(u)}}


def slid(c: str, rule: str | None) -> bool:
    """A let-go stop the score will not count: under "tap" a kill opened on a release is lost
    (coach.dmopen.LOST, "let go, no counter-tap"); under "hs" the opening is not judged. No import of
    coach.dmopen: the strip runs on the system Python (coach.dmstripstart), which has no Xlib for its imports."""
    return c == "release" and (rule or "tap") == "tap"


def say(last: dict | None, rule: str | None = "tap") -> str | None:
    """The strip's one short sentence, read between fights (idea 1797840757-2): the last shot's speed and
    word, then how many of the last 5 were moving: "107 moving, 3/5", "0 counter, 1/5" (counter-strafed),
    "0 still, 1/5" (standing), "0 let go, 1/5" for a let-go stop the score will not count (slid()), or
    "0 stopped, 1/5" for one it counts (rule "hs"); no speed yet (the coach's rows): "moving, 3/5". The counter-strafe
    has a word of its own because it is the stop the score's check asks for (idea 1798639876-3).
    A "moving" shot he was already stopping for (a tap or a release)
    reads "83 early, 2/5": the click came too soon; with a key still held it stays "moving".
    None: no shot yet. The key, the stop and its ms go to detail() (his console) and the rows (coach.dmdrill)."""
    if not last:
        return None
    s, c = last["last"], last["last"]["class"]
    word = c if c != "release" else "let go" if slid(c, rule) else "stopped"
    if c == "moving" and s.get("how") in HOW:
        word = "early"  # clicked while he was already stopping
    where = f"{s['speed']} " if s.get("speed") is not None else ""
    return f"{where}{word}, {round(last['moving_pct'] * last['n'] / 100)}/{last['n']}"


def detail(last: dict | None, rule: str | None = "tap") -> str | None:
    """The long form for his console: "Last 5: 40 % moving · last shot: ✗ moving A/D · 120 u/s"; a
    slid() stop is ✗ too, "✗ let go 64 ms before"; an early click (coach.dmfault) says how he stopped and how
    long before the click: "✗ moving A/D, clicked 55 ms after letting go" or "after a tap"; one out of a step
    from standing adds its press and how many of those there were."""
    if not last:
        return None
    s, c = last["last"], last["last"]["class"]
    if c == "moving":
        what = "moving " + {"ad": "A/D", "ws": "W/S"}.get(s["key"], "")
        if s["ms"] is not None:  # only a counter or release has one: he was stopping
            what = f"{what.strip()}, clicked {s['ms']} ms {HOW.get(s.get('how'), 'after key up')}"
        if "step" in s:
            what += f", a step from standing {s['step']} ms before (number {last['steps']})"
    elif c == "still":
        what = "standing still"
    else:
        what = {"counter": "counter-strafed", "release": "let go"}.get(c, c) + (f" {s['ms']} ms before" if s["ms"] is not None else "")
    bad = c == "moving" or slid(c, rule)
    where = f" · {s['speed']} u/s" if s.get("speed") is not None else ""
    return f"Last {last['n']}: {last['moving_pct']:.0f} % moving · last shot: {'✗' if bad else '✓'} {what.strip()}{where}"
