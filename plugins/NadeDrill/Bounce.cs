// NadeDrill: a throw that bounced back off the wall or the roof in front of him (review
// 1797595598: 10 of his 13 hold-W window smokes burst in T spawn, 2300 to 2650 u short of the
// window, and the result only said "17.2° down" or "jump"). A miss that is not on a sibling's
// target (Sets.cs) is "bounced" when it burst short, under half the way from his release to the
// target (a lineup meant to bounce early still flies on), and either within Bounce.Near of his
// release or its first bounce came within Bounce.SoonS of the release. Its row's result is
// "bounced", a miss like "missed", and "bounce_at" is where it hit (the first bounce, else the
// burst); the result's second line says so instead of the why (Note, Drift.cs), in every view.
// The why stays on the row for the review. coach.nadesuspect never reads a bounced throw as a
// sign of a wrong target (an empty why there is no clean throw: the wall stopped it).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Modules.Utils;

namespace NadeDrill;

public static class Bounce
{
    public const float Near = 600f;   // units from his release
    public const float SoonS = 1f;    // seconds from the release to the first bounce
    public const string Text = "HIT THE WALL IN FRONT: your aim was under the roofline";

    /// <summary>A burst at `land` from a release at `release` aimed at `target` bounced back
    /// (see the file); `firstS`: the first bounce's time after the release, none seen.</summary>
    public static bool Back(float[] release, float[] land, float[] target, float? firstS)
    {
        var d = Throw.Dist(land, release);
        return d < Throw.Dist(target, release) / 2 && (d <= Near || firstS is { } f && f <= SoonS);
    }
}

public sealed partial class NadeDrill
{
    float[]? _releasePos, _bounceAt, _back;   // his feet at the release; the first bounce; a bounced throw's bounce_at
    float? _bounceS;                           // the first bounce's time after the release

    /// <summary>At the release: where he stands, no bounce yet.</summary>
    void BounceFrom(Vector? o)
    {
        _releasePos = o is null ? null : new[] { o.X, o.Y, o.Z };
        (_bounceAt, _bounceS) = (null, null);
    }

    /// <summary>Each tick in flight: the projectile's first bounce, where it is then.</summary>
    void BounceTick(int bounces, float[] at)
    {
        if (_bounceAt != null || bounces <= 0) return;
        (_bounceAt, _bounceS) = (at, Server.CurrentTime - _thrownAt);
        _d.Trace($"first bounce {_bounceS:0.00}s after the release at {at[0]:0},{at[1]:0},{at[2]:0}");
    }

    /// <summary>The row's result; sets _back (bounce_at) on a bounced throw.</summary>
    string Result(bool landed, float[]? land, Spot s)
    {
        _back = !landed && _wrong == null && land != null && _releasePos is { } r && Bounce.Back(r, land, s.Land, _bounceS)
            ? (_bounceAt ?? land).Select(c => MathF.Round(c, 1)).ToArray() : null;
        return landed ? "landed" : _wrong != null ? "wrong_lineup" : _back != null ? "bounced" : "missed";
    }
}
