"""coach.dmconsole.once: what DM's strip no longer says, on his console once per session."""
from __future__ import annotations

from coach import dmconsole


def test_once_per_session() -> None:
    a = {"drill": "dm", "started": 1.0}
    dmconsole.once(a, None)
    dmconsole.once(a, "")
    assert not dmconsole.LOG.exists()
    dmconsole.once(a, "Between maps: Map 2 · 10/72 min")
    dmconsole.once(a, "Between maps: Map 2 · 10/72 min")
    dmconsole.once(a, "Spray past 5 bullets: tap or burst")
    lines = dmconsole.LOG.read_text().splitlines()
    assert [ln.split(" ", 1)[1] for ln in lines] == ["Between maps: Map 2 · 10/72 min", "Spray past 5 bullets: tap or burst"]
    assert len(lines[0].split(" ", 1)[0]) == 8  # HH:MM:SS
    dmconsole.once({"started": 2.0}, "Between maps: Map 2 · 10/72 min")  # the next session says it again
    assert len(dmconsole.LOG.read_text().splitlines()) == 3


def test_a_broken_state_or_log_loses_nothing() -> None:
    dmconsole.STATE.write_text("{")
    dmconsole.LOG.mkdir()  # cannot be opened: no console, no error
    dmconsole.once({"started": 1.0}, "Queue")
    assert dmconsole.STATE.read_text() == '{"started": 1.0, "said": ["Queue"]}'
