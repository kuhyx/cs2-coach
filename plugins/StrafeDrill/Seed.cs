// Where the bot stands at a spot seeded from his DM moving shots (coach.strafeseed, session
// review idea 1797584299-2). GSI gave only his place and view in DM, no enemy, so the bot goes
// where his view meets the world: a trace from his eye along his view (solid, up to Reach u),
// the bot Back u short of what it hit, on the floor under that point (a hull trace down, at
// most Drop u), with his eye on the bot's chest (a solid trace). If not, the point steps Step u
// at a time back toward him, down to MinDist u from him; none fits: no place (the spot is skipped).
using System.Numerics;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using V = CounterStrikeSharp.API.Modules.Utils.Vector;

namespace StrafeDrill;

public static class Seat
{
    const float EyeZ = 64f, ChestZ = 40f;    // a standing player's eye and chest over his feet
    const float Reach = 2000f, Back = 40f, Step = 64f, MinDist = 150f;
    const float Drop = 256f, StepUp = 18f;   // the floor at most this far under the point; a step's height
    const float HalfWidth = 16f, Tall = 72f; // a player's hull
    const float Through = 0.99f;             // a trace this far to its end met nothing

    static readonly TraceOptions Solid = new() { InteractsWith = Contents.Solid };
    static readonly TraceOptions Body = new() { InteractsWith = Masks.PlayerSolid };

    /// <summary>The bot's feet for his `feet` and view (`pitch`, `yaw`, degrees); null when no
    /// place fits. `why`: what the trace along his view met.</summary>
    public static Vector3? Find(Vector3 feet, float pitch, float yaw, CBaseEntity me, out string why)
    {
        var eye = feet with { Z = feet.Z + EyeZ };
        var dir = Dir(pitch, yaw);
        var r = Trace.TraceEndShape(V3(eye), V3(eye + dir * Reach), me, Solid);
        var reach = Reach * Math.Clamp(r.Fraction, 0f, 1f);
        why = r.Fraction >= Through ? $"nothing within {Reach:0} u" : $"the world at {reach:0} u";
        for (var d = reach - Back; d >= MinDist; d -= Step)
        {
            if (Floor(eye + dir * d, me) is not { } at || Flat(at - feet) < MinDist) continue;
            if (Clear(eye, at with { Z = at.Z + ChestZ }, me)) return at;
        }
        return null;
    }

    /// <summary>[pitch, yaw] from the bot's eye at `bot` (feet) to his eye at `me` (feet).</summary>
    public static float[] Facing(Vector3 bot, Vector3 me)
    {
        var d = me - bot;
        var yaw = MathF.Atan2(d.Y, d.X) * 180f / MathF.PI;
        var pitch = -MathF.Atan2(d.Z, Flat(d)) * 180f / MathF.PI;
        return new[] { MathF.Round(pitch, 1), MathF.Round(yaw, 1) };
    }

    /// <summary>The unit vector of a view (Source: pitch down is positive).</summary>
    public static Vector3 Dir(float pitch, float yaw)
    {
        float p = pitch * MathF.PI / 180f, y = yaw * MathF.PI / 180f;
        return new Vector3(MathF.Cos(p) * MathF.Cos(y), MathF.Cos(p) * MathF.Sin(y), -MathF.Sin(p));
    }

    static float Flat(Vector3 d) => MathF.Sqrt(d.X * d.X + d.Y * d.Y);

    static V V3(Vector3 v) => new(v.X, v.Y, v.Z);

    /// <summary>The floor under `p` with room for a player there; null when there is none.</summary>
    public static Vector3? Floor(Vector3 p, CBaseEntity me)
    {
        var down = Trace.TraceHullShape(new V(p.X, p.Y, p.Z + StepUp), new V(p.X, p.Y, p.Z - Drop),
            new V(-HalfWidth, -HalfWidth, 0), new V(HalfWidth, HalfWidth, Tall - StepUp), me, Body);
        if (down.Fraction >= Through || down.Fraction <= 0f || down.IsAllSolid) return null;
        return p with { Z = down.EndPos.Z };
    }

    /// <summary>Nothing solid between his eye and the chest.</summary>
    static bool Clear(Vector3 eye, Vector3 chest, CBaseEntity me) =>
        Trace.TraceEndShape(V3(eye), V3(chest), me, Solid).Fraction >= Through;
}
