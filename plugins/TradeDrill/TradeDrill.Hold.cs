// The killer holds his spot through the fight (kuhy, 2026-12-19, Mirage spot 2/2 "Mate down at Underpass", killer
// 951 u off with a P90: "it is literally impossible to do spot 2/2 when the bot goes the fuck away"). At the cue's
// reaction time bot_stop 0 hands the killer to the game's bot AI, and nothing kept him where he stood: in that
// session's demo (cs2coach_trade_20261219_211709) his shots came 41-447 u off his spot (median ~80 u, 210-447 u on
// 4 reps, walking up Underpass), so the swing point the hint rings (226 u away) no longer saw him, and 12 of the
// spot's 41 reps ended missed_unseen. The peeks drill had the same bug and its leash (PeekReplay.Leash.cs); this is
// its port. Review 1797711430 (idea 1797711430-0): with the first hold (48 u, from where he stood at the cue) spot 2
// still ended with the killer on 4 to 26 HP after 72 to 94 damage, "the bot runs off once he's hurt", so now it is
// the leash of the player's own spot (TradeDrill.Leash.cs): from the tick the cue places the killer on his spot
// (s.Killer.Pos) to the rep's end, a step that takes him more than HoldU (24 u) from that spot puts him back ON it
// (no view change, his ground speed dropped). He still strafes a step, crouches, aims and shoots (the AI, bot_stop 0
// at his react time), but his movement stays what bot_stop 1 was: he is not going anywhere. The row logs
// "killer_drift_u" (his farthest from the spot before a pull; null: no cue), "killer_pulls" (ticks that put him back)
// and "hold_u". A spot with no sight of him within 250 u of his (Swing.cs, swing_u null) is not held: the AI walking
// into view is the only way he sees the killer there. coach.tradehold checks it. No HUD line: nothing is shown.
using System.Numerics;
using CounterStrikeSharp.API.Core;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float HoldU = 24f;   // one strafe step each way: room to fight, none to leave his spot

    float _killerOff;           // his farthest from s.Killer.Pos (2D) before a pull
    int _killerPulls;

    void ResetHold() => (_killerOff, _killerPulls) = (-1f, 0);

    /// <summary>Every tick from the cue: the killer more than HoldU from his spot goes back onto it.</summary>
    void Hold()
    {
        if (_phase != Phase.Live || _look is { Los: false, At: null } || Current?.Killer.Pos is not { Length: 3 } a
            || Killer() is not { PawnIsAlive: true } k || k.PlayerPawn.Value is not { AbsOrigin: { } o } pawn)
            return;
        float dx = o.X - a[0], dy = o.Y - a[1];
        var d = MathF.Sqrt(dx * dx + dy * dy);
        _killerOff = MathF.Max(_killerOff, d);
        if (d <= HoldU) return;
        _killerPulls++;
        var v = pawn.AbsVelocity;
        pawn.Teleport(new Vector3(a[0], a[1], a[2]), null, new Vector3(0f, 0f, v?.Z ?? 0f));
    }

    /// <summary>The rep row's hold fields (TradeDrill.Late.cs LateFields).</summary>
    Dictionary<string, object?> HoldRow() => new()
    {
        ["hold_u"] = HoldU, ["killer_drift_u"] = _killerOff < 0 ? null : MathF.Round(_killerOff, 1), ["killer_pulls"] = _killerPulls,
    };
}
