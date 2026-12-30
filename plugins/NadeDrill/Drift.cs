// NadeDrill: his mouse moving during a throw from the exact angles (review 1797593309: on the
// exact angles he missed the same way twice in a row, spot 15 "3.9° up" both times, so the view
// moved between the placing and the release). The plugin keeps the angles it put him on (StartRep
// on a learn throw, F8, put back when stuck) and reads his eye at the release: the row's "drift"
// is [dpitch, dyaw] in the game's angles (pitch + is down, yaw + is left), null on a throw he aimed
// himself. Past Drift.Max the result says it: "mouse moved 3.9° DOWN during the throw".
using CounterStrikeSharp.API.Core;

namespace NadeDrill;

public static class Drift
{
    public const float Max = 0.5f;   // degrees, as Spot.Why's: more is his mouse

    static float Wrap(float d) => (d % 360f + 540f) % 360f - 180f;

    /// <summary>His eye at the release less the angles he was put on.</summary>
    public static float[] Of(float[] placed, float pitch, float yaw) => new[] { Wrap(pitch - placed[0]), Wrap(yaw - placed[1]) };

    /// <summary>"mouse moved 3.9° DOWN during the throw: ..." (his view's move); null within Max.</summary>
    public static string? Text(float[] d)
    {
        var parts = new List<string>();
        if (MathF.Abs(d[0]) > Max) parts.Add($"{MathF.Abs(d[0]):0.0}° {(d[0] > 0 ? "DOWN" : "UP")}");
        if (MathF.Abs(d[1]) > Max) parts.Add($"{MathF.Abs(d[1]):0.0}° {(d[1] > 0 ? "LEFT" : "RIGHT")}");
        return parts.Count == 0 ? null : $"mouse moved {string.Join(", ", parts)} during the throw:\nhands off the mouse, only click";
    }
}

public sealed partial class NadeDrill
{
    const float TestDriftDeg = 2f;   // self-test: the bot playing me "moves the mouse" this far down on an exact-angles throw
    float[]? _placed, _drift;        // the exact angles he was put on (null: his own aim); his eye's move at the release

    /// <summary>At the release: his eye against the angles he was put on (the self-test moves the bot's first).</summary>
    void DriftAt(CCSPlayerPawn pawn)
    {
        FeetAt(pawn);   // StandOff.cs
        if (_placed is not { } a) return;
        if (_d.Test)
        {
            pawn.EyeAngles.X = a[0] + TestDrift();   // OwnPic.cs
            pawn.EyeAngles.Y = a[1];
        }
        _drift = Drift.Of(a, pawn.EyeAngles.X, pawn.EyeAngles.Y);
        _d.Trace($"drift at the release: {_drift[0]:0.0} pitch, {_drift[1]:0.0} yaw");
    }

    /// <summary>The result's second line: the lineup he threw instead (Sets.cs, in every view), a
    /// bounce back (Bounce.cs, in every view), the
    /// same wrong aim again (SameAim.cs), the mouse's move if past Drift.Max, a repeated miss (SameMiss.cs), else a miss's why or a landing's
    /// edge line (Edge.cs; a call: where he stood on a miss, StandOff.cs).</summary>
    string Note(bool landed) => _wrong != null ? _why : _back != null ? Bounce.Text : _firstText ?? _sameAim ?? (_drift is { } d && Drift.Text(d) is { } m ? m
        : _same != null && !_bounced && _view != "call" ? _same : _view == "call" ? CallNote(landed) : landed ? _edge ?? "" : _why);
}
