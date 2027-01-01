"""Rule DM's stills of his long sprays (idea 1798833068-3): coach.dmsprayframes, its 2 of the 12
places in coach.reviewframes.pick and the plan in coach.drillframes."""
from __future__ import annotations

import gzip
import tempfile
import unittest
from pathlib import Path

from coach import drillframes, dmsprayframes as S, reviewframes as R

T0 = 1_800_000_000.0


def log(folder: str, events: list[tuple[float, str, str]]) -> list[Path]:
    """A key log with these (seconds after T0, kind, code)."""
    p = Path(folder) / "k.csv.gz"
    with gzip.open(p, "wt") as f:
        f.write(f"# anchor unix={T0} xtime=0\n")
        f.writelines(f"{round(t * 1000)},{k},{c},0\n" for t, k, c in events)
    return [p]


def hold(a: float, b: float) -> list[tuple[float, str, str]]:
    return [(a, "b+", "1"), (b, "b-", "1")]


def rec(**ev) -> dict:
    return {"drill": "dm", "started": T0, "ended": T0 + 600, "evidence": ev}


def got(r: dict, clicks: list) -> list[tuple[float, bool | None, str]]:
    with tempfile.TemporaryDirectory() as d:
        return [(round(e["u"] - T0, 1), e["won"], e["at"]) for e in S.events(r, log(d, clicks))]


class Events(unittest.TestCase):
    def test_holds_and_kills(self) -> None:
        clicks = [*hold(10, 11), *hold(20, 20.6), *hold(30, 30.2), *hold(40, 41), (41.1, "b+", "1"),
                  (41.2, "b-", "1"), (50, "b+", "1")]  # the last one never let go
        a, b, c = got(rec(kills_t=[T0 + 11.4, T0 + 41.3]), clicks)
        self.assertEqual(a, (10.0, True, "a spray starts (mouse1 held 1000 ms, about 11 bullets): a kill followed"))
        self.assertEqual(b[:2], (20.0, False))
        self.assertEqual(c[:2], (40.0, False))  # that kill is the next press's
        self.assertEqual(got(rec(), clicks)[0][1:], (None, "a spray starts (mouse1 held 1000 ms, about 11 bullets)"))

    def test_what_is_no_spray(self) -> None:
        clicks = [*hold(5, 6), *hold(10, 11), *hold(20, 21), *hold(30, 31), *hold(40, 41),
                  (49, "k+", "Tab"), (49.5, "b+", "3"), *hold(50, 51), (52, "k-", "Tab")]
        r = rec(wins=[[T0 + 8, T0 + 600]], guns_t=[[T0 + 25, "weapon_knife"], [T0 + 35, "weapon_ak47"]],
                rules={"dead_t": [[T0 + 10, T0 + 12], [T0 + 40.3, T0 + 42]], "away_t": [[T0 + 19, T0 + 22]]})
        # before the map, dead, away, a knife, cut by his death at 0.3 s, the scoreboard
        self.assertEqual(got(r, clicks), [])

    def test_no_log(self) -> None:
        self.assertEqual(S.events(rec(), []), [])


def ev(u: float, kind: str, won: bool | None = None) -> dict:
    return {"u": T0 + u, "lead": 0.0, "tier": 1 if kind in ("counter", "death") else 0, "kind": kind,
            "won": won, "at": kind}


def kinds(evs: list[dict]) -> dict:
    out: dict = {}
    for m in R.pick(evs, T0, 600):
        k = m["at"] or "spread"
        out[k] = out.get(k, 0) + 1
    return out


class Pick(unittest.TestCase):
    SPRAYS = [ev(15 + 20 * i, "spray", i % 2 == 0) for i in range(6)]
    REST = [ev(100 + 20 * i, "moving") for i in range(20)] + [ev(105 + 20 * i, "counter") for i in range(10)] \
        + [ev(110 + 20 * i, "death") for i in range(10)]

    def test_two_places_from_the_moving(self) -> None:
        self.assertEqual(kinds(self.REST), {"moving": 7, "counter": 3, "death": 2})
        self.assertEqual(kinds(self.REST + self.SPRAYS), {"spray": 2, "moving": 5, "counter": 3, "death": 2})
        two = [m for m in R.pick(self.REST + self.SPRAYS, T0, 600) if m["at"] == "spray"]
        self.assertEqual(sorted(e["won"] for e in self.SPRAYS if e["u"] in [m["u"] for m in two]), [False, True])

    def test_one_kind_or_unknown_or_alone(self) -> None:
        won = [e for e in self.SPRAYS if e["won"]]
        self.assertEqual(kinds(self.REST + won), {"spray": 1, "moving": 6, "counter": 3, "death": 2})
        self.assertEqual(kinds([ev(15, "spray"), ev(35, "spray")] + self.REST)["spray"], 1)
        self.assertEqual(kinds(self.SPRAYS), {"spray": 2, "spread": 10})
        self.assertEqual({m["at"] for m in R.pick(self.SPRAYS, None, 600)}, {None})


class Plan(unittest.TestCase):
    def test_dm_only(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            logs = log(d, hold(10, 11))
            p = drillframes.plan(rec(), [(T0 + 5, "moving")], logs)
            self.assertEqual([e["kind"] for e in p["evs"]], ["moving", "spray"])
            self.assertTrue(p["spread"])
            self.assertIsNone(drillframes.plan(rec() | {"drill": "x"}, [], logs)["evs"])


if __name__ == "__main__":
    unittest.main()
