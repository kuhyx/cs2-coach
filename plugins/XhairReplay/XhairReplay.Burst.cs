// XhairReplay: a held spray at long range ends the rep "sprayed" (Burst.cs, idea 1797606364-4).
using CounterStrikeSharp.API.Core;
using System.Numerics;

namespace XhairReplay;

public sealed partial class XhairReplay
{
    BurstRun _burst = new();  // this rep's shots as bursts (StartRep makes a new one)

    /// <summary>His distance along the ground, now; 0 when either is missing.</summary>
    float GroundNow()
    {
        if (_d.Me()?.PlayerPawn.Value?.AbsOrigin is not { } a || _d.Bot()?.PlayerPawn.Value?.AbsOrigin is not { } b) return 0;
        return Vector2.Distance(new Vector2(a.X, a.Y), new Vector2(b.X, b.Y));
    }

    /// <summary>A shot of his in a live rep: ends the rep "sprayed" at the 4th shot of a burst at range.</summary>
    void BurstShot(float now, Spot s)
    {
        var ground = GroundNow();
        if (!Burst.Sprayed(s.Me.Weapon, ground, _burst.Shot(now, ground))) return;
        _d.Trace($"sprayed: {_burst.Run} shots in a burst at {ground:0}u (the limit {Burst.Limit(s.Me.Weapon):0}u)");
        _note = Burst.Note;
        EndRep("sprayed");
    }

    /// <summary>The rep row's burst fields: the longest burst and his distance then.</summary>
    Dictionary<string, object?> BurstRow() => new()
    {
        ["burst_max"] = _burst.Max, ["burst_u"] = _burst.MaxU is { } u ? Math.Round(u) : null,
    };
}
