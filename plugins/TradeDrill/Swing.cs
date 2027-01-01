// Can he see the killer from where he stands, and if not, where is the nearest place he can (review 1797609737:
// spot 2, Bombsite A, had 7 missed_unseen in 20 reps, 4 of them with the red line on: from under the wall there is
// no line of sight to it). Real traces (CounterStrikeSharp Trace, as XhairReplay/Sight.cs and SprayDrill/Sight.cs):
// from his standing eye to the killer's head, neck and right shoulder, 2 of the 3 clear (solid only: players,
// glass and smoke don't block). Blocked: the 16 u grid around his spot, out to MaxU, walked from his spot (a hull
// sweep a step's height up, then the floor under it, so a point behind a wall or off the map is never offered),
// nearest first by straight-line distance; the first whose eye sees the killer is the swing point. Null Los: the
// server has no trace.
using System.Numerics;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using V = CounterStrikeSharp.API.Modules.Utils.Vector;

namespace TradeDrill;

/// <summary>Seen from the start (Los), else the swing point's feet (At) and how far it is (U, 2D); none found: null.
/// Learned: At came from his own trades, the search found none (TradeDrill.Learn.cs).</summary>
public readonly record struct Look(bool? Los, Vector3? At = null, float? U = null, bool Learned = false);

public static class Swing
{
    public const float Grid = 16f, MaxU = 250f;
    const float EyeZ = 64f, HeadZ = 64f;
    const float NeckDrop = 6f, ShoulderDrop = 10f, ShoulderOut = 9f;
    const float HalfWidth = 16f, Tall = 72f, StepUp = 18f, Drop = 64f;
    const float Through = 0.99f;
    const int Need = 2;

    static readonly TraceOptions Solid = new() { InteractsWith = Contents.Solid };
    static readonly TraceOptions Body = new() { InteractsWith = Masks.PlayerSolidBrushOnly };

    /// <summary>His feet, the killer's feet; `me` the pawn the traces ignore.</summary>
    public static Look Find(Vector3 feet, Vector3 killer, CBaseEntity? me)
    {
        var head = killer with { Z = killer.Z + HeadZ };
        try
        {
            if (Sees(feet, head, me)) return new Look(true, feet, 0f);
            var n = (int)(MaxU / Grid);
            var floor = new Dictionary<(int, int), float> { [(0, 0)] = feet.Z };
            var open = new PriorityQueue<(int I, int J), float>();
            open.Enqueue((0, 0), 0f);
            while (open.TryDequeue(out var c, out var d))
            {
                var at = new Vector3(feet.X + c.I * Grid, feet.Y + c.J * Grid, floor[c]);
                if (d > 0 && Sees(at, head, me)) return new Look(false, at, d);
                foreach (var (di, dj) in new[] { (1, 0), (-1, 0), (0, 1), (0, -1) })
                {
                    var nb = (c.I + di, c.J + dj);
                    var u = Grid * MathF.Sqrt(nb.Item1 * nb.Item1 + nb.Item2 * nb.Item2);
                    if (u > MaxU || Math.Abs(nb.Item1) > n || Math.Abs(nb.Item2) > n || floor.ContainsKey(nb)) continue;
                    if (Step(at, new Vector3(feet.X + nb.Item1 * Grid, feet.Y + nb.Item2 * Grid, at.Z), me) is not { } z) continue;
                    floor[nb] = z;
                    open.Enqueue(nb, u);
                }
            }
            return new Look(false);
        }
        catch (Exception)
        {
            return new Look(null);
        }
    }

    /// <summary>From `from` (feet) to `to` (same height): room for his hull on the way a step up, and the floor
    /// under `to` at most Drop below; its height, or null.</summary>
    static float? Step(Vector3 from, Vector3 to, CBaseEntity? me)
    {
        var lo = new V(-HalfWidth, -HalfWidth, 0);
        var hi = new V(HalfWidth, HalfWidth, Tall - StepUp);
        var way = Trace.TraceHullShape(new V(from.X, from.Y, from.Z + StepUp), new V(to.X, to.Y, to.Z + StepUp), lo, hi, me!, Body);
        if (way.Fraction < Through) return null;
        var down = Trace.TraceHullShape(new V(to.X, to.Y, to.Z + StepUp), new V(to.X, to.Y, to.Z - Drop), lo, new V(HalfWidth, HalfWidth, 1f), me!, Body);
        if (down.Fraction >= Through || down.IsAllSolid) return null;
        return down.EndPos.Z;
    }

    /// <summary>His standing eye over `feet` sees 2 of the head, neck and right shoulder.</summary>
    static bool Sees(Vector3 feet, Vector3 head, CBaseEntity? me) => SeesFrom(feet with { Z = feet.Z + EyeZ }, head, me);

    /// <summary>`eye` sees 2 of the head, neck and right shoulder (TradeDrill.Seen.cs: his eye as it is now).</summary>
    public static bool SeesFrom(Vector3 eye, Vector3 head, CBaseEntity? me) => Clear(eye, head, me, Need) >= Need;

    /// <summary>How many of the 3 traces from `eye` to the head, neck and right shoulder are clear, counted up to `stop`.</summary>
    public static int Clear(Vector3 eye, Vector3 head, CBaseEntity? me, int stop = 3)
    {
        float dx = head.X - eye.X, dy = head.Y - eye.Y, len = MathF.Sqrt(dx * dx + dy * dy);
        var right = len > 0 ? new Vector3(dy / len, -dx / len, 0) : Vector3.Zero;
        var clear = 0;
        foreach (var p in new[] { head, head with { Z = head.Z - NeckDrop }, (head with { Z = head.Z - ShoulderDrop }) + right * ShoulderOut })
            if (Trace.TraceEndShape(new V(eye.X, eye.Y, eye.Z), new V(p.X, p.Y, p.Z), me!, Solid).Fraction >= Through && ++clear >= stop)
                break;
        return clear;
    }

    /// <summary>The HUD's "swing 120 u right": the point's way from his start yaw, to 10 u.</summary>
    public static string Way(Vector3 from, Vector3 to, float yaw)
    {
        float dx = to.X - from.X, dy = to.Y - from.Y;
        var rel = MathF.Atan2(dy, dx) * 180f / MathF.PI - yaw;
        rel = ((rel % 360f) + 540f) % 360f - 180f;  // + is to his left
        var (deg, side) = (MathF.Abs(rel), rel > 0 ? "left" : "right");
        var dir = deg <= 30 ? "forward" : deg <= 75 ? $"forward-{side}" : deg <= 105 ? side : deg <= 150 ? $"back-{side}" : "back";
        return $"swing {MathF.Max(10f, MathF.Round(MathF.Sqrt(dx * dx + dy * dy) / 10f) * 10f):0} u {dir} to see him";
    }
}
