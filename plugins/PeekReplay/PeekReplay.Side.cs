// PeekReplay: a two-enemy spot's sentence names the side the killer is on, idea 1798832836-4 (review 1798832836: the
// screen said "AK first: 0/2" on Palace Interior, but PlaceOther gives the other bot the killer's own gun, so both men
// held an AK; on Connector vs Bombsite A "SWING: tap, then click" took its place and he never heard of the second man,
// who came 10 to 12° right all three times). Builds on ideas 1797866339-2 and 1797867216-2 (PeekReplay.Big.cs). The
// two men's bearings from his own match position at EngageT: "Killer LEFT: 0/2" or "Killer RIGHT: 0/2" (the killer
// against the other man), "Two men: 0/2" under SameDeg. On a swing spot too, its rule then goes to his console.
// Rows of a two-bot rep: "killer_side_deg" (+: the killer is LEFT of the other man) and "two_hud" (the sentence before
// the rep, whichever it was).
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const double SameDeg = 3;   // bearings closer than this name no side
    string? _twoHud;

    /// <summary>A two-enemy spot (PeekReplay.Other.cs): where the one to shoot first is.</summary>
    string? FirstHud()
    {
        if (Current is not { } s || !TwoBot(s)) return null;
        var word = SideDeg(s) is { } d && Math.Abs(d) >= SameDeg ? $"Killer {(d > 0 ? "LEFT" : "RIGHT")}" : "Two men";
        return $"{word}: {_progress!.Heads}";
    }

    /// <summary>This rep's other bot path (null: one bot); self-test: the killer's own, OtherLagS behind.</summary>
    List<float[]>? OtherPath(Spot s) => _d.Test
        ? (TestOther ? s.Frames.Select(f => f.Select((v, i) => i == 0 ? v + OtherLagS : v).ToArray()).ToList() : null)
        : s.Other is { Count: > 1 } p && _d.On("second_enemy") ? p : null;

    /// <summary>The killer's bearing less the other man's, from his match position at EngageT (+: LEFT).</summary>
    double? SideDeg(Spot s)
    {
        if (OtherPath(s) is not { } other || s.MeFrames.Count == 0) return null;
        var me = Path16.At(s.MeFrames, s.EngageT);
        double Bearing(Pose p) => Math.Atan2(p.Y - me.Y, p.X - me.X) * 180 / Math.PI;
        var diff = Bearing(Path16.At(s.Frames, s.EngageT)) - Bearing(Path16.At(other, s.EngageT));
        return Math.Round(((diff % 360) + 540) % 360 - 180, 1);
    }

    /// <summary>A two-bot rep's first replay tick (OtherTick): the sentence on screen, and the swing rule it took the
    /// place of on his console.</summary>
    void SideSaid()
    {
        if (_twoHud != null || Current is not { } s) return;
        _twoHud = BigLine();
        if (SwingRep && _twoHud == FirstHud()) _d.Console($"{s.Label}: SWING: tap, then click (a win counts only on a counter-strafe)");
    }

    /// <summary>The row's fields (OtherRow).</summary>
    void SideRow(Dictionary<string, object?> row)
    {
        row["killer_side_deg"] = _otherPath != null && Current is { } s ? SideDeg(s) : null;
        row["two_hud"] = _otherPath != null ? _twoHud : null;
    }
}
