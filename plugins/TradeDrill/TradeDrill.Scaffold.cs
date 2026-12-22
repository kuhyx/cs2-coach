// After 2 held reps in a row, 2 semi-auto reps with a P250, idea 1797770943-3 (review 1797770943: he held the CZ on
// 10 reps, always 100 ms between shots, the CZ's auto rate: 0 trades; in lap 4 he still held despite "NOT COUNTED:
// tap, don't hold", which never told him what went wrong). A semi-auto gun makes each extra shot a new click.
// On a tap_far spot (Tap.cs) with the CZ, ScaffoldAfter held reps in a row of that spot (one of its reps not held
// starts the count again; void and afk reps don't count) serve its next ScaffoldReps reps with ScaffoldGun: the spot
// stays (no Progress.Next) from that held rep to the last scaffold rep, and the scaffold reps don't count (no
// Progress.Record: no clearing, ladder, park or hint step; coach.tradevoid.counted drops them from the score and the
// gate). Then the match weapon again (Next after the last one: after a miss that is the same spot, Run + 1). A held
// rep on the CZ after that starts the count again. The CZ only: the other pistols are semi-auto already.
// HUD budget: the held rep's one result sentence names his gap ("HELD: 100 ms between shots, tap every 0.25 s",
// Tap.cs TapText, in place of "NOT COUNTED: tap, don't hold" and "LOST: tap, don't hold"); the rep that arms it
// adds "Next 2 reps here: a P250" to his console only; a scaffold rep's sentence before the cue is ScaffoldLine in
// place of "Your mate is about to go down" (Big.cs). No new line, no new flash.
// Rows: "scaffold" (true on the P250 reps), "weapon" the gun he had; coach.tradescaffold.
// Self-test: any gun on a tap rep counts as the CZ and TestScaffoldAfter held rep arms it; a scaffold rep is no
// tap rep (Tap.cs ResetTap).
using DrillCore;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const int ScaffoldAfter = 2;      // held reps in a row of a spot
    const int TestScaffoldAfter = 1;  // the self-test's
    const int ScaffoldReps = 2;       // P250 reps then
    const string ScaffoldGun = "weapon_p250";
    const string AutoPistol = "weapon_cz75a";
    const string ScaffoldLine = "P250: one click, one shot";

    readonly Dictionary<int, int> _heldRun = new(), _scaffoldLeft = new();  // per spot
    bool _scaffold, _armed;  // this rep has the P250; this rep's end armed the scaffold

    int SpotNow => _progress?.Current ?? 0;

    /// <summary>His side for the rep (StartRep's equip): the spot's, or the P250 on a scaffold rep.</summary>
    Side Armed(Spot s)
    {
        _scaffold = _scaffoldLeft.GetValueOrDefault(SpotNow) > 0;
        return _scaffold ? new Side { Weapon = ScaffoldGun, Pos = s.Me.Pos, Ang = s.Me.Ang } : s.Me;
    }

    /// <summary>The gun he has this rep.</summary>
    string Gun(Spot s) => _scaffold ? ScaffoldGun : s.Me.Weapon;

    /// <summary>The spot's held reps in a row and scaffold reps left after a rep: a scaffold rep takes one off; a
    /// held rep at the gate adds one to the run, and at `after` the run starts again with ScaffoldReps left.</summary>
    public static (int Run, int Left) ScaffoldStep(int run, int left, bool scaffold, bool gate, bool held, int after)
    {
        if (scaffold) return (0, Math.Max(0, left - 1));
        run = gate && held ? run + 1 : 0;
        return run >= after ? (0, ScaffoldReps) : (run, left);
    }

    /// <summary>A rep's end (Tapped, its final result): the spot's count; a void rep leaves it as it was.</summary>
    void NoteScaffold(string result)
    {
        _armed = false;
        if (result == Void || Current is not { } s) return;
        var i = SpotNow;
        var (run, left) = ScaffoldStep(_heldRun.GetValueOrDefault(i), _scaffoldLeft.GetValueOrDefault(i), _scaffold,
            _tapFar && (_d.Test || s.Me.Weapon == AutoPistol), Held, _d.Test ? TestScaffoldAfter : ScaffoldAfter);
        _armed = !_scaffold && left > 0;
        (_heldRun[i], _scaffoldLeft[i]) = (run, left);
        if (_armed) _d.Trace($"held {(_d.Test ? TestScaffoldAfter : ScaffoldAfter)} in a row: the next {ScaffoldReps} reps of {s.Label} with the P250");
    }

    /// <summary>The rep counts (Progress.Record): not void, not a scaffold rep.</summary>
    bool Counts(string result) => result != Void && !_scaffold;

    /// <summary>The next spot or try (Progress.Next): not void, no scaffold rep left on this spot.</summary>
    bool Moves(string result) => result != Void && _scaffoldLeft.GetValueOrDefault(SpotNow) == 0;

    /// <summary>The console's rest line on the rep that armed it ("" else).</summary>
    string ScaffoldNote() => _armed ? $"\nNext {ScaffoldReps} reps here: a P250, one click a shot (not counted)" : "";
}
