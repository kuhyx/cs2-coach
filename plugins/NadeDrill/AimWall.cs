// NadeDrill: the aim cross in front of a near wall (kuhy, 2026-12-20: molotov and HE lineups "often
// do not show at all" WHERE TO THROW; the HE at Ninja window, aimed into the frame a few units
// from his eye). The cross went AimDist along the angles, behind the wall in front of him, hidden.
// Now a trace from his eye along the angles stops it WallBack short of the first solid it meets
// (WallMin at the least), as big to his eye as before; no trace on this server: AimDist, as before.
using CounterStrikeSharp.API.Modules.Utils;
using V = CounterStrikeSharp.API.Modules.Utils.Vector;

namespace NadeDrill;

public sealed partial class NadeDrill
{
    const float WallBack = 8f, WallMin = 16f;
    static readonly TraceOptions WallLos = new() { InteractsWith = Contents.Solid };
    static bool _noWallTrace;   // the trace threw once: the cross at its own distance from then on

    /// <summary>How far along its angles the aim cross goes: Spot.AimAt, or short of a wall.</summary>
    float AimReach(Spot s)
    {
        var d = s.AimAt();
        if (_noWallTrace || s.Pos is not { Length: 3 } q || s.AimPoint(d) is not { } a || _d.Me()?.PlayerPawn.Value is not { } me) return d;
        try
        {
            var r = Trace.TraceEndShape(new V(q[0], q[1], q[2] + s.Eye), new V(a[0], a[1], a[2]), me, WallLos);
            if (r.Fraction >= 1f) return d;
            var at = MathF.Min(d, MathF.Max(WallMin, r.Fraction * d - WallBack));
            _d.Trace($"aim cross at {at:0} u: a wall {r.Fraction * d:0} u along the angles");
            return at;
        }
        catch (Exception e)
        {
            _noWallTrace = true;
            _d.Trace($"no trace ({e.Message}): the aim cross at its own distance");
            return d;
        }
    }
}
