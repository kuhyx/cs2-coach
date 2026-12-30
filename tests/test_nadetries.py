"""coach.nadetries: the self-test's special copies thrown only as often as their checks need."""
from __future__ import annotations

from coach import (
    nadecentre,
    nadeexact,
    nadeheld,
    nadehelp,
    naderush,
    nadeselfflash,
    nadetest,
    nadetries,
    nadewrongcall,
)


def test_labels_are_the_copies() -> None:
    ends = {nadetest.WRONG, nadetest.SUSPECT, nadehelp.NEAR, naderush.RUSH, nadeheld.HELD, nadewrongcall.CALL, nadeselfflash.SELF, nadecentre.TEST,
            nadeexact.TEST, nadetest.nadenudge.TEST, nadetest.nademarks.WALL, nadetest.naderefind.END}
    assert set(nadetries.TRIES) == ends
    assert all(n >= 2 for n in nadetries.TRIES.values())   # a counted first miss keeps its next throw


def test_cap() -> None:
    spots = [{"label": "A"}, {"label": "A" + nadehelp.NEAR}, {"label": "F" + nadeselfflash.SELF}, {"label": "F" + nadeselfflash.FACE}, {}]
    got = nadetries.cap(spots)
    assert [s.get("tries") for s in got] == [None, 2, 7, None, None]
    assert "tries" not in spots[1]   # copies, the staged spots untouched
