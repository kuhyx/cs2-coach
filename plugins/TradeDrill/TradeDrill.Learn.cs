// The swing point learned from his own trades (review 1798831481: at Bombsite A and Short Stairs the 250 u search
// (Swing.cs) finds none, so there was no green ring and the window stayed 5 s; both late kills were there; yet he
// first has a line about 232 u and 354 u from his start). The coach sends such a spot "swing_at" (the median
// saw_pos of his traded reps there, coach.tradelearn). Only where Swing.Find found no point is it Look.At and
// Look.U, so the ring, the killer's hold and the long-swing window (TradeDrill.Sight.cs) apply. The spot then logs
// {event: "swing_learned", spot, label, me, killer, at, swing_u} in place of "no_trade_spot": it names the spot's
// traded reps for the next session. Rep rows log "swing_learned" and "ring" (the green ring was drawn).
// On a spot's first counted rep the ring comes without a hint too, when the swing is over LongU (his first reps on
// those two spots ended afk with nothing to walk to).
// Self-test: the spot with "test_blind" is searched as if out of sight (its killer stands in view for the bot).
using System.Text.Json.Serialization;
using CounterStrikeSharp.API.Core;
using V3 = System.Numerics.Vector3;

namespace TradeDrill;

public sealed partial class Spot
{
    [JsonPropertyName("swing_at")] public float[]? SwingAt { get; set; }
    [JsonPropertyName("test_blind")] public bool TestBlind { get; set; }
}

public sealed partial class TradeDrill
{
    bool _ringShown;  // this rep's green ring was drawn (row "ring")

    /// <summary>The spot's look: the search's; none found and the coach sent his point: that one.</summary>
    Look SwingLook(Spot s, V3 feet, V3 killer, CBaseEntity? me)
    {
        var l = _d.Test && s.TestBlind ? new Look(false) : Swing.Find(feet, killer, me);
        if (!OutOfReach(l) || At(s.SwingAt) is not { } at) return l;
        var u = System.Numerics.Vector2.Distance(new(feet.X, feet.Y), new(at.X, at.Y));
        _d.Row(new Dictionary<string, object?>
        {
            ["event"] = "swing_learned", ["spot"] = _progress?.Current + 1, ["label"] = s.Label,
            ["me"] = s.Me.Pos, ["killer"] = s.Killer.Pos, ["at"] = s.SwingAt, ["swing_u"] = MathF.Round(u),
        });
        return new Look(false, at, u, Learned: true);
    }

    /// <summary>Entering Wait: a long swing's ring on the spot's first counted rep (a hinted rep draws its own).</summary>
    void FirstRing()
    {
        _ringShown = false;
        if (_progress is { Hinted: false } p && LongSwing && p.Tries[p.Current] == 0) Ring();
    }
}
