// Has he seen the killer? His eye's traces to the killer's head, not the radar (review 1797711430: on spot 2, 950 u
// down the dark tunnel Game.Spotted fails, so 6 of 12 missed_unseen reps had hits on the killer, one with 81 damage
// in 5 hits and saw_s null, and a long swing's killer clock never started). The same eye-to-head test as
// XhairReplay/Sight.cs (idea 1797519772-0) and the swing point's (Swing.cs SeesFrom): from his eye now (origin +
// view offset, crouched or not) to the killer's head, neck and right shoulder, 2 of 3 clear. Null when the server
// has no trace (the caller falls back to Game.Spotted, as XhairReplay does).
using System.Numerics;
using CounterStrikeSharp.API.Core;

namespace TradeDrill;

public static class Seen
{
    const float HeadZ = 64f;  // a standing player's eye over his feet, without a view offset

    static bool _broken;  // the trace threw once: this server has none, Spotted from then on

    /// <summary>His eye sees the killer's head now (2 of 3 traces clear), or null when there is no trace to ask.</summary>
    public static bool? HeadVisible(CCSPlayerController me, CCSPlayerController killer) =>
        Traced(me, killer, (eye, head, mp) => Swing.SeesFrom(eye, head, mp));

    /// <summary>How many of the 3 traces are clear now (the row's saw_traces_of_3), or null when there is no trace.</summary>
    public static int? ClearTraces(CCSPlayerController me, CCSPlayerController killer) =>
        Traced(me, killer, (eye, head, mp) => Swing.Clear(eye, head, mp));

    static T? Traced<T>(CCSPlayerController me, CCSPlayerController killer, Func<Vector3, Vector3, CCSPlayerPawn, T> ask) where T : struct
    {
        if (_broken) return null;
        var mp = me.PlayerPawn.Value;
        var kp = killer.PlayerPawn.Value;
        if (mp?.AbsOrigin is not { } o || kp?.AbsOrigin is not { } b) return null;
        try
        {
            return ask(new Vector3(o.X, o.Y, o.Z + Up(mp)), new Vector3(b.X, b.Y, b.Z + Up(kp)), mp);
        }
        catch (Exception)
        {
            _broken = true;
            return null;
        }
    }

    static float Up(CCSPlayerPawn p) => p.ViewOffset?.Z is > 0 and var z ? z : HeadZ;
}
