// Can he see the bot's head, now? Eye-to-head line-of-sight traces, not the radar's spotting
// (session review idea 1797519772-0, Mirage spot 6, B vs Catwalk: Game.Spotted flagged the bot
// as seen at tick 0 while he stood behind the catwalk boxes, and a rep timed out "unseen" with
// him in plain view on the crosshair). Three traces from his eye: to the bot's head, his neck and
// his shoulder (the right one, as he sees the bot). The head counts as seen when at least 2 of
// the 3 reach the bot unblocked (they hit the bot, or nothing before the point). Glass and smoke
// don't block; walls, boxes and props do. Null when the server has no trace (the caller falls
// back to Game.Spotted then).
using System.Numerics;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using V = CounterStrikeSharp.API.Modules.Utils.Vector;

namespace XhairReplay;

public static class Sight
{
    const float HeadZ = 64f;        // a standing player's head over his feet, without a view offset
    const float NeckDrop = 6f;      // the neck under the head
    const float ShoulderDrop = 10f; // the shoulder under the head ...
    const float ShoulderOut = 9f;   // ... and this far to the side
    const float Through = 0.99f;    // a trace this far to its point met nothing in between
    const int Need = 2;             // of the 3 traces

    static readonly TraceOptions Los = new()
    {
        InteractsWith = Contents.Solid | Contents.Hitbox | Contents.Player,
    };

    static bool _broken;  // the trace threw once: this server has none, Spotted from then on

    /// <summary>The bot's head can be seen from my eye now (2 of 3 traces clear), or null when
    /// there is no trace to ask.</summary>
    public static bool? HeadVisible(CCSPlayerController me, CCSPlayerController bot)
    {
        if (_broken) return null;
        var mp = me.PlayerPawn.Value;
        var bp = bot.PlayerPawn.Value;
        if (mp?.AbsOrigin is not { } o || bp?.AbsOrigin is not { } b) return null;
        var eye = new Vector3(o.X, o.Y, o.Z + (mp.ViewOffset?.Z is > 0 and var ez ? ez : HeadZ));
        var head = new Vector3(b.X, b.Y, b.Z + (bp.ViewOffset?.Z is > 0 and var hz ? hz : HeadZ));
        try
        {
            var clear = 0;
            foreach (var p in Points(eye, head))
                if (Clear(eye, p, mp, bp) && ++clear >= Need) return true;
            return false;
        }
        catch (Exception)
        {
            _broken = true;
            return null;
        }
    }

    /// <summary>Head, neck and the right shoulder (as seen from the eye).</summary>
    public static Vector3[] Points(Vector3 eye, Vector3 head)
    {
        var dx = head.X - eye.X;
        var dy = head.Y - eye.Y;
        var len = MathF.Sqrt(dx * dx + dy * dy);
        var right = len > 0 ? new Vector3(dy / len, -dx / len, 0) : Vector3.Zero;
        return new[]
        {
            head,
            head with { Z = head.Z - NeckDrop },
            new Vector3(head.X, head.Y, head.Z - ShoulderDrop) + right * ShoulderOut,
        };
    }

    static bool Clear(Vector3 eye, Vector3 to, CBaseEntity me, CBaseEntity bot)
    {
        var r = Trace.TraceEndShape(new V(eye.X, eye.Y, eye.Z), new V(to.X, to.Y, to.Z), me, Los);
        return r.Fraction >= Through || r.HitEntity() is { } e && e.Index == bot.Index;
    }
}
