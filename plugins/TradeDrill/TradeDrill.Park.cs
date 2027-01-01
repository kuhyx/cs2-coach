// The rep row's park fields (Model.Park.cs has the rules; coach.tradepark and coach.tradelap replay them on these).
namespace TradeDrill;

public sealed partial class TradeDrill
{
    /// <summary>"parked": the spot's first rep back (a void rep is no rep of it); "lap_spots": the lap's spots, 1-based;
    /// "filler": played only so that a parked spot does not come twice in a row; "rests", on the counted rep that
    /// rested its spot alone: where its two stood, the coach's name for it next session (coach.tradepark).</summary>
    Dictionary<string, object?> ParkRow(string result)
    {
        var p = _progress!;
        var row = new Dictionary<string, object?>
        {
            ["parked"] = result != Void && p.Returned,
            ["filler"] = p.Filler,
            ["lap_spots"] = Enumerable.Range(0, p.Count).Where(i => p.In[i]).Select(i => i + 1).ToArray(),
        };
        if (Counts(result) && p.Rested && Current is { } s) row["rests"] = new { me = s.Me.Pos, killer = s.Killer.Pos };
        return row;
    }
}
