// NadeDrill: a lineup that leaves on misses comes back at the exact angles (review 1797683317:
// Mid Doors from Suicide bounced off the scaffolding 4 of 4, even 2.6° off; its levels went
// blind, hints, hints, hints, never the exact angles, and it never came back in the session).
// - BouncesToLearn "bounced" results in a row on a spot (Bounce.cs; a shown or knife-edge
//   throw neither adds nor breaks the run) make its next try "learn": the exact angles with every mark, shown (it
//   counts nowhere), then the marks again.
// - A spot that leaves after Tally.MissesToSkip misses in a row comes back ComebackAfter spots
//   later (or Tally.ComebackWaitS after, once no other spot is left; Wait.cs): learn (shown), then
//   hints, then one blind throw. Its rows say "retest": true, "retest_why": "left_on_misses" (a
//   plain retest's "landed_with_marks", else null); only its blind throw is a retest the score
//   counts (coach.nadescore "retests"), none moves a stage (coach.nadeplan.stage).
namespace NadeDrill;

public sealed partial class Tally
{
    public const int BouncesToLearn = 2;   // bounced results in a row: the next try on the exact angles
    public const int ComebackAfter = 3;    // other spots between leaving on misses and the comeback
    public const string LeftOnMisses = "left_on_misses", LandedWithMarks = "landed_with_marks";

    bool _comeback;                 // this retest is a comeback: learn -> hints -> blind
    int _bounceSpot = -1, _bounces; // the spot of the bounced run and its length

    /// <summary>This throw's "retest_why", set by Record before it moves on.</summary>
    public string? RowWhy { get; private set; }

    /// <summary>The spot left on misses: back ComebackAfter spots later, from the exact angles (a
    /// plain retest queued for it gives way).</summary>
    void QueueComeback(int spot, float now)
    {
        _due.RemoveAll(d => d.Spot == spot);
        _due.Add(new Due(spot, Visits + 1 + ComebackAfter, now, true));
    }

    /// <summary>A comeback's learn or hints throw: the next rung, true (the retest goes on).</summary>
    bool ComebackStep()
    {
        if (!_comeback || Level == "retest") return false;
        Level = Level == "learn" ? "hints" : "retest";
        return true;
    }

    /// <summary>After a throw's Record: a bounced run of BouncesToLearn on `spot` (the throw's), still
    /// on, puts the next try on the exact angles.</summary>
    public void Bounced(int spot, bool bounced, bool shown)
    {
        if (shown) return;
        (_bounceSpot, _bounces) = bounced && Try > 0 ? (spot, _bounceSpot == spot ? _bounces + 1 : 1) : (-1, 0);   // moved on: none
        if (_bounces < BouncesToLearn || Retesting) return;
        (Level, Streak, _bounces) = ("learn", 0, 0);
    }
}

public sealed partial class NadeDrill
{
    /// <summary>The row's "retest_why"; a bounced run's next try (on every row, Help.cs).</summary>
    void Comeback(Dictionary<string, object?> row)
    {
        row["retest_why"] = _tally?.Why;   // a blind lap's: "lap" (Spare.cs)
        row["promoted"] = _tally?.RowUp;   // Promote.cs
        row["pair_call"] = _tally?.RowPair == true && _view == "call";   // WrongCall.cs
        row["wrong_by"] = _wrongBy;   // WrongAim.cs
        ClosingRow(row);   // Closing.cs
        row["wait_s"] = WaitS();   // Wait.cs
        _tally?.Bounced(row.GetValueOrDefault("spot") is int n ? n - 1 : -1, row.GetValueOrDefault("result") is "bounced",
            _shown || row.GetValueOrDefault("knife_edge") is true);   // a knife-edge bounce: as if not thrown
    }
}
