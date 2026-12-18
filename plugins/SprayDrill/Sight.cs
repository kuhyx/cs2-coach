// Can he see the bot's chest from the spot? (session review idea 1797521996-0, Mirage spot 1,
// Underpass: "the door hid him", and a whole FAMAS magazine aimed dead at the chest hit
// nothing.) At each spot's start a trace from his eye to the bot's chest (solid, hitbox and
// player contents, as XhairReplay/Sight.cs; his own pawn ignored): clear when it runs the whole
// way or hits the bot. Blocked by a door: the door goes, then the trace again. Blocked by
// anything else: his spot moves sideways, never toward the bot (a spray from closer is not
// scored), 16 to 64 u either side, the nearest place with room for him, a floor under him
// and his eye on the chest. None: the spot has no sight. After a spray: most of his bullets
// flew at the chest but stopped well short of it, so something was in between.
using System.Numerics;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using V = CounterStrikeSharp.API.Modules.Utils.Vector;

namespace SprayDrill;

/// <summary>What the trace at the spot's start found. How: clear | door | nudged | blocked |
/// untraced (the server has no trace). Feet: the nudged spot; Door: the door in the way; Hit:
/// what the trace from the spot met and where (for the server trace).</summary>
public readonly record struct Look(string How, Vector3? Feet = null, float Nudge = 0, CEntityInstance? Door = null, string? Hit = null);

public static class Sight
{
    const float EyeZ = 64f;           // a standing player's eye over his feet
    const float Through = 0.99f;      // a trace this far to its point met nothing in between
    const float Step = 16f, Far = 64f;  // the sideways nudges: 16, 32, 48, 64 u, left and right
    const float HalfWidth = 16f, Tall = 72f, StepUp = 18f;  // a player's hull; a step he walks up
    const float Drop = 64f;           // a nudged spot's floor at most this far under the spot
    public const float ShortU = 32f;  // a bullet that stopped this far before the chest's distance ...
    public const float OnLineU = 24f; // ... while it flew this close to the chest: something in between

    static readonly TraceOptions Los = new() { InteractsWith = Contents.Solid | Contents.Hitbox | Contents.Player };
    static readonly TraceOptions Body = new() { InteractsWith = Masks.PlayerSolid };

    /// <summary>His eye from `feet` to the bot's chest at `chest`.</summary>
    public static Look Check(Vector3 feet, Vector3 chest, CBaseEntity me, CBaseEntity bot)
    {
        try
        {
            var eye = feet with { Z = feet.Z + EyeZ };
            if (!Blocked(eye, chest, me, bot, out var hit, out var what)) return new Look("clear");
            if (hit?.DesignerName.Contains("door") == true) return new Look("door", Door: hit, Hit: what);
            foreach (var k in Nudges())
                if (Stand(feet, Side(feet, chest) * k, me) is { } at && !Blocked(at with { Z = at.Z + EyeZ }, chest, me, bot, out _, out _))
                    return new Look("nudged", at, MathF.Abs(k), Hit: what);
            return new Look("blocked", Hit: what);
        }
        catch (Exception)
        {
            return new Look("untraced");
        }
    }

    /// <summary>16, -16, 32, -32 ... 64, -64: the nearest first, right then left.</summary>
    public static IEnumerable<float> Nudges()
    {
        for (var k = Step; k <= Far; k += Step)
        {
            yield return k;
            yield return -k;
        }
    }

    /// <summary>Unit vector to his right as he faces the chest, flat: a nudge along it keeps his
    /// distance (never toward him).</summary>
    public static Vector3 Side(Vector3 feet, Vector3 chest)
    {
        var d = new Vector2(chest.X - feet.X, chest.Y - feet.Y);
        return d.Length() > 0 ? Vector3.Normalize(new Vector3(d.Y, -d.X, 0)) : Vector3.UnitX;
    }

    /// <summary>Something between his eye and the chest; `hit`: what (the world is one too);
    /// `what`: its name and the point the trace met it, how far along.</summary>
    static bool Blocked(Vector3 eye, Vector3 chest, CBaseEntity me, CBaseEntity bot, out CEntityInstance? hit, out string what)
    {
        var r = Trace.TraceEndShape(new V(eye.X, eye.Y, eye.Z), new V(chest.X, chest.Y, chest.Z), me, Los);
        hit = r.Fraction >= Through ? null : r.HitEntity();
        var e = r.EndPos;
        what = $"{hit?.DesignerName ?? "nothing"} at {e.X:0},{e.Y:0},{e.Z:0} ({r.Fraction:0.00} of the way)";
        return r.Fraction < Through && hit?.Index != bot.Index;
    }

    /// <summary>Where he stands `off` from `feet`: room for his hull on the way and there (from a
    /// step's height up), and the floor under it; null when there is none.</summary>
    static Vector3? Stand(Vector3 feet, Vector3 off, CBaseEntity me)
    {
        var to = feet + off;
        var lo = new V(-HalfWidth, -HalfWidth, 0);
        var hi = new V(HalfWidth, HalfWidth, Tall - StepUp);
        var way = Trace.TraceHullShape(new V(feet.X, feet.Y, feet.Z + StepUp), new V(to.X, to.Y, to.Z + StepUp), lo, hi, me, Body);
        if (way.Fraction < Through) return null;
        var down = Trace.TraceHullShape(new V(to.X, to.Y, to.Z + StepUp), new V(to.X, to.Y, to.Z - Drop), lo, new V(HalfWidth, HalfWidth, 1f), me, Body);
        if (down.Fraction >= Through || down.IsAllSolid) return null;
        return to with { Z = down.EndPos.Z };
    }

    /// <summary>Bullets aimed at the chest (within OnLineU at its distance) whose first impact
    /// came ShortU or more before it: they hit something in between.</summary>
    public static int Short(IReadOnlyList<Shot> shots, Vector3 chest) =>
        shots.Count(s => s.Impact is { } p && Vector3.Distance(s.Eye, p) < Vector3.Distance(s.Eye, chest) - ShortU
            && Vector3.Distance(s.Eye + Vector3.Normalize(p - s.Eye) * Vector3.Distance(s.Eye, chest), chest) <= OnLineU);

    /// <summary>Most of the bullets that hit anything (`shortN` of them short) stopped short on the line to his chest.</summary>
    public static bool Blocked(int shortN, IReadOnlyList<Shot> shots) => shortN * 2 > shots.Count(s => s.Impact != null);
}
