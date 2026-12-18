"""coach.utiltarget: the match target after a throw, how far off his bursts were, F8's match angles."""
from __future__ import annotations

from coach import utildrill as U
from coach import utiltarget as T


def lo(u: float) -> dict:
    return {"u": u, "long": -u, "left": 0.0, "up": 0.0}


def row(spot: int = 1, lap: int = 1, tri: int = 1, first: bool = False, u: float | None = 300.0, **kw) -> dict:
    r = {"spot": spot, "lap": lap, "try": tri, "first": first, "target": tri > 1 or bool(kw.get("shown")),
         "useful": False, "land": [1.0, 2.0, 3.0] if u is not None else None, "land_off": lo(u) if u is not None else None}
    return r | kw


def test_score_medians_first_and_retries_not_shown() -> None:
    rs = [row(first=True, u=870.0), row(spot=2, first=True, u=575.0), row(spot=3, first=True, u=None),
          row(tri=2, u=120.0), row(spot=2, tri=2, u=60.0), row(spot=2, tri=2, u=900.0, shown=True)]
    assert T.score(rs) == {"land_off_first": 722.5, "land_off_retry": 90.0}
    assert T.score([]) == {"land_off_first": None, "land_off_retry": None}
    assert T.score([{"first": True, "land_off": {"u": "x"}}, {"first": True}])["land_off_first"] is None


def test_utildrill_score_carries_them() -> None:
    g = U.score([row(first=True, u=200.0) | {"useful": True}, row(tri=2, u=40.0)])
    assert (g["land_off_first"], g["land_off_retry"], g["tried"]) == (200.0, 40.0, 1)


def test_targeted() -> None:
    ok = [row(first=True), row(tri=2), row(spot=2, shown=True), row(spot=3, u=None)]
    assert T.targeted(ok)
    assert not T.targeted([])
    assert not T.targeted([{"land": [0, 0, 0]}])                              # an old row: no try, no target
    assert not T.targeted([row(tri=2) | {"target": False}])                   # a retry with no target
    assert not T.targeted([row() | {"target": True}])                         # a first try shown it
    assert not T.targeted([row() | {"land_off": None}])                       # it burst, no distance
    assert not T.targeted([row() | {"land_off": {"u": 3.0}}])                 # no long, left, up


def test_shown_ok() -> None:
    assert T.shown_ok([row(first=True), row(spot=2, shown=True)])
    assert not T.shown_ok([row(first=True)])                                  # F8 never pressed
    assert not T.shown_ok([row(shown=True, first=True)])                      # a shown throw counted


def test_nearer() -> None:
    assert T.nearer([row(u=300.0), row(tri=2, u=40.0), row(spot=2, u=None)])
    assert not T.nearer([row(u=40.0), row(tri=2, u=300.0)])                   # the retry farther
    assert not T.nearer([row(u=300.0), row(lap=2, tri=2, u=40.0)])            # another visit
    assert not T.nearer([])
    # the lap's second visit of a spot behind the match (exact both) does not hide the first one's
    assert T.nearer([row(u=300.0), row(tri=2, u=40.0), row(u=40.0, again=True), row(tri=2, u=40.0, again=True)])


def test_checks_named() -> None:
    names = [n for n, _ in T.checks([])]
    assert len(names) == 3 and not any(ok for _, ok in T.checks([]))
    assert all(n in dict(U.test_checks([])) for n in names)


def test_client_cfg_binds_f8() -> None:
    cfg = U.client_cfg()
    assert 'bind "F6" "css_util_again"' in cfg and 'bind "F8" "css_util_show"' in cfg
