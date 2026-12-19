// A spot he can't trade from, and the height on the rest (review 1797710241340, round 19: "the enemy was hidden
// behind the wall on another height ... I would have to rush the boxes and jump on short"). Out of sight from his
// spot with no swing point within Swing.MaxU (Look {Los: false, U: null}: only a jump gets him there), the spot's
// first rep logs {event: "no_trade_spot", spot, label, me, killer} (his feet and the killer's, as the session gave
// them) once: coach.tradereach leaves it out of his later sessions. The self-test logs one for each of the map's real
// spots it probes out of reach ("probe": true). A killer over AboveU above him (the spot's "killer_dz",
// coach.tradebusy) adds "killer ABOVE you: aim high" to the hint line.
using System.Text.Json.Serialization;

namespace TradeDrill;

public sealed partial class Spot
{
    /// <summary>The killer's Z minus his in the match (coach.tradebusy), null on an older spot file.</summary>
    [JsonPropertyName("killer_dz")] public float? KillerDz { get; set; }
}

public sealed partial class TradeDrill
{
    const float AboveU = 64f;

    static bool OutOfReach(Look l) => l is { Los: false, U: null };

    /// <summary>A look just traced: out of reach, its row (`spot` 1-based, null for a probe).</summary>
    void NoReach(Look l, string label, float[]? me, float[]? killer, int? spot)
    {
        if (!OutOfReach(l)) return;
        _d.Row(new Dictionary<string, object?>
        {
            ["event"] = "no_trade_spot", ["spot"] = spot, ["label"] = label, ["me"] = me, ["killer"] = killer,
        }.Concat(spot == null ? new Dictionary<string, object?> { ["probe"] = true } : new()).ToDictionary(kv => kv.Key, kv => kv.Value));
    }

    /// <summary>The hint line's height part, "" unless the killer stands over AboveU above him.</summary>
    static string HeightText(Spot s) => s.KillerDz > AboveU ? ", killer ABOVE you: aim high" : "";
}
