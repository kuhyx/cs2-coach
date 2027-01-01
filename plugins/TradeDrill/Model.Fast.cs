// A spot he already trades at full speed starts there (coach.tradefast: "stage0" in session.json), not on the
// slow killer (reviews 1798832249, 1798832736: slow reps never count for the gate). Each rep row logs both feet,
// by which a later session knows the spot; the spot's first counted row says where its stage came from.
using System.Text.Json.Serialization;

namespace TradeDrill;

public sealed partial class Spot
{
    [JsonPropertyName("stage0")] public int Stage0 { get; set; }
}

public sealed partial class Progress
{
    /// <summary>The session's spots with a stage0 start at full speed; before Load, whose kept stages win.</summary>
    public void StartFast(IReadOnlyList<Spot> spots)
    {
        for (var i = 0; i < Math.Min(Count, spots.Count); i++)
            if (spots[i].Stage0 > 0) Stage[i] = Top;
        Widen();
    }

    /// <summary>The current spot's rep row, after Record: counted and its first try, its stage was the session's.</summary>
    public Dictionary<string, object?> FastRow(Spot s, bool counted)
    {
        var row = new Dictionary<string, object?> { ["me"] = s.Me.Pos, ["killer"] = s.Killer.Pos };
        if (s.Stage0 > 0 && counted && Tries[Current] == 1) row["stage_from"] = "earlier sessions";
        return row;
    }
}
