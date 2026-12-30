"""The lineups drill's self-test of a wrong lineup caught by where it burst (the plugin's
WrongCall.cs; review 1797769308: on the Up Balcony call he threw Cart's Mid flash, it burst 13 u
from Mid's target, and the row said "missed", 1895 u off, with no wrong_lineup, because only a
set's siblings were checked).

coach.nadetest stages CALL, a copy of the first spot in no set, its target 2000 u off along y and
its first throw exact (the first's own throw): it bursts on the first's target, so its first
throw is a "wrong_lineup" naming the first, its why "you threw ...". The next blind laps serve
a wrong call's two lineups one after the other as calls: two rows in a row "pair_call", view
"call", the called one's and the thrown one's.
"""
from __future__ import annotations

from coach import nadewrongaim

CALL = " (wrong call)"   # the staged copy's label ends so (WrongCall.cs WrongCallTest)
OFF = 2000.0             # units along y from the first's target


def stage(first: dict) -> dict:
    """CALL: the first spot's copy, its own target OFF away, in no set."""
    land = first["land"]
    return {k: v for k, v in first.items() if k != "set"} | {
        "label": first["label"] + CALL, "land": [land[0], land[1] + OFF, *land[2:]], "stage": "aim"}


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """`reps`: the self-test's throw rows, in order."""
    wrong = [r for r in reps if str(r.get("label")).endswith(CALL) and r.get("first") and not r.get("retest")]
    pairs = {(r.get("label"), r.get("wrong_lineup")) for r in reps if r.get("result") == "wrong_lineup"}
    served = [(a.get("label"), b.get("label")) for a, b in zip(reps, reps[1:])
              if a.get("pair_call") and b.get("pair_call") and a.get("view") == b.get("view") == "call"]
    return [("a first throw that burst on another lineup's target (no set) was a wrong_lineup naming it, its why \"you threw ...\"",
             bool(wrong) and wrong[0].get("result") == "wrong_lineup" and f"{wrong[0].get('wrong_lineup')}{CALL}" == wrong[0]["label"]
             and str(wrong[0].get("why")).startswith("you threw ")),
            ("the next lap served a wrong call's two lineups one after the other as calls, the called one first (pair_call)",
             any(p in pairs for p in served) and all(r.get("view") == "call" for r in reps if r.get("pair_call"))),
            *nadewrongaim.checks(reps)]
