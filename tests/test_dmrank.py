"""coach.dmhint.hint on the map: one message on the strip, by rank (gun, video, demo, fault, map
target, tallies); each one it outranks goes to his console (coach.dmconsole), once a session."""
from __future__ import annotations

import pytest

from coach import dmconsole, dmdemo, dmfault, dmhint, dmoffgun, dmstep, dmvideo

GUN, VIDEO, DEMO = "Not your gun: buy AK/M4A1-S", "Video not recording: restarted it", "Demo not recording: press Scroll Lock"
FAULT, STEP = "Shooting mid-strafe 6/20", "Map 2 target: ≤ 25 % moving · now 31 %"
A, EV = {"drill": "dm", "started": 0.0}, {"seen_map": True, "on_map": True, "rules": {"lost": {"weapon_knife": 1}}}
TALLY = "Not your gun (knife): 1 kills not counted"


def say(monkeypatch: pytest.MonkeyPatch, **on: str | None) -> str | None:
    for mod, name, text in ((dmoffgun, "warn", GUN), (dmvideo, "look", VIDEO), (dmdemo, "follow", DEMO),
                            (dmfault, "cue", FAULT), (dmstep, "live", STEP)):
        monkeypatch.setattr(mod, name, lambda *_, t=on.get(name, text): t)
    return dmhint.hint(A, EV, now=10.0)


def console() -> list[str]:
    text = dmconsole.LOG.read_text() if dmconsole.LOG.exists() else ""  # nothing outranked: no console yet
    return [line.split(" ", 1)[1] for line in text.splitlines()]


def test_the_gun_first_and_the_rest_on_his_console(monkeypatch: pytest.MonkeyPatch) -> None:
    assert say(monkeypatch) == GUN  # one sentence, never joined
    assert console() == [VIDEO, DEMO, FAULT, STEP, TALLY]
    assert say(monkeypatch) == GUN
    assert len(console()) == 5  # once per session


@pytest.mark.parametrize(("off", "shown"), [(("warn",), VIDEO), (("warn", "look"), DEMO), (("warn", "look", "follow"), FAULT),
                                            (("warn", "look", "follow", "cue"), STEP), (("warn", "look", "follow", "cue", "live"), TALLY)])
def test_each_replaces_the_next(monkeypatch: pytest.MonkeyPatch, off: tuple[str, ...], shown: str) -> None:
    assert say(monkeypatch, **dict.fromkeys(off)) == shown
    assert shown not in console()
