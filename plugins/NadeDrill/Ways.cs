// NadeDrill: lineups that land on one spot, one way at a time (review 1797595598: 6 of the 10
// spots served were smokes for the same Window, 16 of 26 throws on one call, 1 landed).
// coach.nadeways serves of such a group only the mastered ways and the easiest not yet mastered,
// each with "ways": [k, n] and its callout "Smoke: Window, 1 of 6 ways". The call view shows the
// callout as it is; outside it the HUD's first line and the start flash say it too, after a
// set's "From Xbox: CT SPAWN" when the way is in a set (Sets.cs).
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed partial class Spot
{
    /// <summary>[this way, of how many] to its landing spot (coach.nadeways); null: the only one.</summary>
    [JsonPropertyName("ways")] public int[]? Ways { get; set; }
}

public sealed partial class NadeDrill
{
    /// <summary>", 1 of 6 ways" for a way of a group, else "".</summary>
    static string WayOf(Spot s) => s.Ways is [var k, var n] ? $", {k} of {n} ways" : "";

    /// <summary>"Smoke: Window, 1 of 6 ways" for a way of a group, else "".</summary>
    static string WaysCall(Spot s) => s.Ways is [_, _] ? s.Callout ?? s.Label + WayOf(s) : "";
}
