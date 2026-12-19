// Where the decoy bot stands (idea 1797709033595-0): an angle spot's second way in. coach.xhairdecoy
// writes an estimate along his match yaw (the killer's range, on his floor level); here it is
// traced on the server, as StrafeDrill's Seat does for its bot: from his eye along that line, up to
// the estimate's distance but never past a wall, the bot Back u short of it, on the floor under the
// point (a hull trace down, at most Drop u) with a solid-free line from his eye to the bot's chest.
// If not, the point steps Step u at a time back toward him, down to MinDist u from him; none fits:
// no decoy (the rep is the killer's, the row says "from_fit": false).
using System.Numerics;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using V = CounterStrikeSharp.API.Modules.Utils.Vector;

namespace XhairReplay;

public static class Way
{
    const float EyeZ = 64f, ChestZ = 40f;    // a standing player's eye and chest over his feet
    const float Back = 40f, Step = 64f, MinDist = 150f;
    const float Drop = 256f, StepUp = 18f;   // the floor at most this far under the point; a step's height
    const float HalfWidth = 16f, Tall = 72f; // a player's hull
    const float Through = 0.99f;             // a trace this far to its end met nothing

    static readonly TraceOptions Solid = new() { InteractsWith = Contents.Solid };
    static readonly TraceOptions Body = new() { InteractsWith = Masks.PlayerSolid };

    /// <summary>The decoy bot's feet for his `feet` and the estimate `want` (feet); null when no
    /// open floor fits along the line or the server has no trace.</summary>
    public static Vector3? Find(Vector3 feet, Vector3 want, CBaseEntity me)
    {
        var flat = new Vector3(want.X - feet.X, want.Y - feet.Y, 0);
        if (flat.Length() < MinDist) return null;
        var dir = Vector3.Normalize(flat);
        var eye = feet with { Z = feet.Z + EyeZ };
        try
        {
            var reach = flat.Length() * Math.Clamp(Trace.TraceEndShape(V3(eye), V3(eye + flat), me, Solid).Fraction, 0f, 1f);
            for (var d = reach - Back; d >= MinDist; d -= Step)
            {
                if (Floor(eye + dir * d, me) is not { } at || Flat(at - feet) < MinDist) continue;
                if (Trace.TraceEndShape(V3(eye), V3(at with { Z = at.Z + ChestZ }), me, Solid).Fraction >= Through) return at;
            }
        }
        catch (Exception)
        {
            return null;  // a server without traces: the killer's way only
        }
        return null;
    }

    /// <summary>[pitch, yaw] from the bot's eye at `bot` (feet) to his eye at `me` (feet).</summary>
    public static float[] Facing(Vector3 bot, Vector3 me)
    {
        var d = me - bot;
        return new[] { MathF.Round(-MathF.Atan2(d.Z, Flat(d)) * 180f / MathF.PI, 1),
                       MathF.Round(MathF.Atan2(d.Y, d.X) * 180f / MathF.PI, 1) };
    }

    static float Flat(Vector3 d) => MathF.Sqrt(d.X * d.X + d.Y * d.Y);

    static V V3(Vector3 v) => new(v.X, v.Y, v.Z);

    /// <summary>The floor under `p` with room for a player there; null when there is none.</summary>
    static Vector3? Floor(Vector3 p, CBaseEntity me)
    {
        var down = Trace.TraceHullShape(new V(p.X, p.Y, p.Z + StepUp), new V(p.X, p.Y, p.Z - Drop),
            new V(-HalfWidth, -HalfWidth, 0), new V(HalfWidth, HalfWidth, Tall - StepUp), me, Body);
        if (down.Fraction >= Through || down.Fraction <= 0f || down.IsAllSolid) return null;
        return p with { Z = down.EndPos.Z };
    }
}
