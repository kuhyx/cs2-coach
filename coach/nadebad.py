"""A knife-edge lineup leaves the session that finds it (NadeDrill BadLineup.cs, review 1798458821: "A Short
From Outside Long" was tagged fragile on its 11th throw, then got 13 more, 24 of the session's 79; its landed and
missed aims were 0.1° apart, so they could teach him nothing).

The throw that is itself a knife-edge miss (coach.nadeknife) of a lineup with nadeknife.N of them, those from before
its first landing too (coach.nadeknifeback), is the lineup's last one: its row says "dropped", no retest or comeback
follows, the next lineup is up. The last lineup left stays. Why not on the tag alone: BadLineup.cs. It is no
lineup he failed: kept() takes a missed first throw of it out of the gate's (coach.nadescore). The next plan
serves another way to the landing (coach.nadefragile), as before. Rows without the field dropped nothing."""
from __future__ import annotations

from coach import nadeknife, nadeknifeback

BAD = " (bad lineup) (learn)"   # the self-test's copy (BadLineup.cs's BadTest): lands, then misses with the same aim


def dropped(rows: list[dict]) -> set[tuple]:
    """(session, label) of the lineups dropped in `rows`."""
    return {(r.get("session"), r.get("label")) for r in rows if r.get("dropped") is True}


def kept(reps: list[dict], first: list[dict]) -> list[dict]:
    """`first` (counted first throws) without the missed ones of a lineup dropped in `reps`."""
    bad = dropped(reps)
    return [r for r in first if r.get("landed") or (r.get("session"), r.get("label")) not in bad]


def stage(ss: list[dict]) -> list[dict]:
    """BAD: a copy of the first spot, in no set, at learn."""
    return [{k: v for k, v in s.items() if k not in ("set", "recall", "recall_n")} | {"label": s["label"] + BAD, "stage": "learn"}
            for s in ss[:1]]


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows, in order."""
    want = [r.get("knife_edge") is True and w.edge >= nadeknife.N for r, w in zip(rows, nadeknifeback.replay(rows))]
    got = dropped(rows)
    last = {(r.get("session"), r.get("label")): r for r in rows}   # each lineup's last throw
    return [(f"a lineup's {nadeknife.N}nd knife-edge miss was its last throw of the session, no retest after it (dropped; {len(got)})",
             any(str(label).endswith(BAD) for _, label in got) and all(r.get("dropped") is w for r, w in zip(rows, want))
             and all(last[k].get("dropped") is True for k in got))]
