// The killer holds his spot through the fight (kuhy, 2026-12-19, Mirage spot 2/2 "Mate down at Underpass", killer
// 951 u off with a P90: "it is literally impossible to do spot 2/2 when the bot goes the fuck away"). At the cue's
// reaction time bot_stop 0 hands the killer to the game's bot AI, and nothing kept him where he stood: in that
// session's demo (cs2coach_trade_20261219_211709) his shots came 41-447 u off his spot (median ~80 u, 210-447 u on
// 4 reps, walking up Underpass), so the swing point the hint rings (226 u away) no longer saw him, and 12 of the
// spot's 41 reps ended missed_unseen. The peeks drill had the same bug and its leash (PeekReplay.Leash.cs); this is
// its port: from the cue on, the killer stays within HoldU of where he stood at the cue. He still strafes, crouches,
// aims and shoots there (the AI), but a step that takes him farther is undone (put back on the edge, his outward
// speed dropped). The row logs "killer_off" (his farthest before a pull; null: no cue), "killer_pulls" (ticks that
// pulled him) and "hold_u". A spot with no sight of him within 250 u of his (Swing.cs, swing_u null) is not held: the
// AI walking into view is the only way he sees the killer there. coach.tradehold checks it.
using System.Numerics;
using CounterStrikeSharp.API.Core;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float HoldU = 48f;   // a strafe step or two each way: room to fight, none to leave his spot

    float[]? _holdAt;          // the killer's feet (x, y) at the cue
    float _killerOff;
    int _killerPulls;

    void ResetHold() => (_holdAt, _killerOff, _killerPulls) = (null, 0f, 0);

    /// <summary>Every tick from the cue: the killer past HoldU of where he stood then, back onto its edge.</summary>
    void Hold()
    {
        if (_phase != Phase.Live || _look is { Los: false, At: null } || Killer() is not { PawnIsAlive: true } k || k.PlayerPawn.Value is not { AbsOrigin: { } o } pawn)
            return;
        if (_holdAt is not { } a)
        {
            _holdAt = new[] { o.X, o.Y };
            return;
        }
        float dx = o.X - a[0], dy = o.Y - a[1];
        var d = MathF.Sqrt(dx * dx + dy * dy);
        _killerOff = MathF.Max(_killerOff, d);
        if (d <= HoldU) return;
        _killerPulls++;
        float ux = dx / d, uy = dy / d;
        Vector3? vel = null;
        if (pawn.AbsVelocity is { } v)
        {
            var outward = MathF.Max(0f, v.X * ux + v.Y * uy);
            vel = new Vector3(v.X - outward * ux, v.Y - outward * uy, v.Z);
        }
        pawn.Teleport(new Vector3(a[0] + ux * HoldU, a[1] + uy * HoldU, o.Z), null, vel);
    }

    /// <summary>The rep row's hold fields (TradeDrill.Late.cs LateFields).</summary>
    Dictionary<string, object?> HoldRow() => new()
    {
        ["hold_u"] = HoldU, ["killer_off"] = _holdAt == null ? null : MathF.Round(_killerOff, 1), ["killer_pulls"] = _killerPulls,
    };
}
