"""coach.tradescaffold: after held CZ reps in a row, P250 reps that count nowhere; the self-test's check."""
from pathlib import Path

from coach import tradedrill, tradevoid
from coach import tradescaffold as S

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "TradeDrill"
CZ = "weapon_cz75a"


def rep(result="lost", spot=1, held=False, scaffold=False, weapon=CZ, **kw):
    return {"result": result, "traded": result == "traded", "spot": spot, "held": held, "tap_far": True,
            "scaffold": scaffold, "weapon": weapon, "stage": 1, "secs": 1.0} | kw


def p250(result="traded", spot=1):
    return rep(result, spot, scaffold=True, weapon=S.GUN)


def test_score():
    rs = [rep(held=True), p250(), p250("lost"), rep("traded")]
    assert S.score(rs) == {"scaffold_reps": 2, "scaffold_traded": 1}
    assert S.score([rep()]) == {"scaffold_reps": 0, "scaffold_traded": 0}


def test_scaffold_reps_count_nowhere():
    rs = [rep("traded"), rep(held=True), p250(), p250("lost")]
    assert tradevoid.counted(rs) == rs[:2]
    g = tradedrill.score(rs)
    assert (g["reps"], g["scaffold_reps"], g["scaffold_traded"]) == (2, 2, 1)


def test_checks_good():
    good = [rep("traded", 2), rep("traded_held", held=True), {"event": "late_kill"}, p250(), rep("void", scaffold=True,
            weapon=S.GUN), rep("afk"), p250("lost"), rep("traded", 2), rep("traded")]
    assert S.checks(good) == [(S.CHECK, True)]
    # in the drill: two held reps in a row arm it; one not held between starts the count again
    two = [rep(held=True), rep(), rep(held=True), rep(held=True, spot=2), rep(held=True), p250(), p250(), rep()]
    assert S.checks(two, after=S.AFTER) == [(S.CHECK, True)]
    assert S.checks([rep(held=True), p250()]) == [(S.CHECK, True)]  # the session ended in it


def test_checks_bad():
    assert S.checks([]) == [(S.CHECK, False)]
    assert S.checks([rep(), rep()]) == [(S.CHECK, False)]  # no scaffold row
    assert S.checks([rep(held=True), rep()]) == [(S.CHECK, False)]  # armed, not served
    assert S.checks([rep(), p250()]) == [(S.CHECK, False)]  # not armed
    assert S.checks([rep(held=True), p250(spot=2)]) == [(S.CHECK, False)]  # another spot
    assert S.checks([rep(held=True), p250(), rep(scaffold=True)]) == [(S.CHECK, False)]  # the CZ
    assert S.checks([rep(held=True), p250(), p250(), p250()]) == [(S.CHECK, False)]  # one too many
    assert S.checks([rep(held=True), p250(), p250(), rep(weapon=S.GUN)]) == [(S.CHECK, False)]  # not his gun back
    assert S.checks([rep(held=True, tap_far=False), p250()]) == [(S.CHECK, False)]  # off the gate
    assert S.checks([rep(held=True) | {"scaffold": None}, p250()]) == [(S.CHECK, False)]  # not logged


def test_wired_into_the_drill():
    names = [n for n, _ in tradedrill.test_checks([rep()])]
    assert S.CHECK in names
    assert "scaffold_reps" in tradedrill.score([rep()])
    assert "scaffold" in (tradedrill.__doc__ or "")


def test_the_plugins_rule():
    cs = (PLUGIN / "TradeDrill.Scaffold.cs").read_text()
    for s in (f"ScaffoldAfter = {S.AFTER};", f"TestScaffoldAfter = {S.TEST_AFTER};", f"ScaffoldReps = {S.REPS};",
              f'ScaffoldGun = "{S.GUN}";', f'AutoPistol = "{CZ}";',
              "bool Counts(string result) => result != Void && !_scaffold;"):
        assert s in cs
    main = (PLUGIN / "TradeDrill.cs").read_text()
    for s in ("Game.Fragile(Armed(s))", "Judge(result);", "if (Moves(result))", '["weapon"] = Gun(s)'):
        assert s in main
    assert "if (!Counts(result)) return;" in (PLUGIN / "TradeDrill.Master.cs").read_text()  # before Progress.Record
    tap = (PLUGIN / "TradeDrill.Tap.cs").read_text()
    assert '$"HELD: {TapGapMs(_tapAt)} ms between shots, tap every 0.25 s" + ScaffoldNote()' in tap
    assert '["scaffold"] = _scaffold' in tap and "NoteScaffold(result);" in tap
