// Where he looked and how fast he moved at the cue, idea 1797609176-4 (review 1797609176: two kinds of loss, on
// the killer but walking (t 139.4, A+W held, shot at 0.76 s) and facing about 90° away (t 288.67), and the rows
// could not tell them apart; 5 of the 7 cue stills had a movement key held). At the cue the row logs "cue_speed"
// (his speed, u/s) and "cue_off_deg" (degrees between his view and the line from his eye to the killer's head,
// yaw and pitch combined, coach.xhairreplay.off_deg's measure); at his first shot "shot_off_deg", the same angle.
// The TRADE! flash names one cause after the word, on its line (no line added: the HUD budget): "TRADE!  looking
// 85° away" over CueOffMax, else "TRADE!  moving at the cue: 140 u/s" over his gun's limit (its accurate speed, 34 %
// of its top speed, TradeDrill.Stop.cs Limit). No flash of its own: DrillCore's one flash slot goes to the last
// Flash(), so a later one (a hit, the result with its first-shot line) replaces it as it replaced TRADE! before.
// coach.tradecue splits the losses by these: off_angle, moving, aim.
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float CueOffMax = 30f;  // his view further than this off the killer's head at the cue: off_angle
    const float EyeZ = 64f;       // a standing player's eye over his feet, when the pawn has no view offset

    float? _cueSpeed, _cueOff, _shotOff;

    void ResetCue() => _cueSpeed = _cueOff = _shotOff = null;

    /// <summary>At the cue: his speed and view off the killer's head; the TRADE! flash's line on them ("" if fine).</summary>
    string CueNote(Spot s, CCSPlayerController killer)
    {
        if (_d.Me() is not { } me) return "";
        _cueSpeed = MathF.Round(Game.Speed(me), 1);
        _cueOff = OffDeg(me, killer);
        _d.Trace($"cue: {_cueSpeed} u/s (limit {Limit(s)}), {_cueOff}° off his head");
        return _cueOff > CueOffMax ? $"  looking {_cueOff:0}° away"
            : _cueSpeed > Limit(s) ? $"  moving at the cue: {_cueSpeed:0} u/s" : "";
    }

    /// <summary>Degrees between his view and the line from his eye to the killer's head, now (null: no pawn).</summary>
    static float? OffDeg(CCSPlayerController me, CCSPlayerController? killer) =>
        Angles(me, killer) is { } a ? (float)Math.Round(Math.Sqrt(a.Left * a.Left + a.Up * a.Up), 1) : null;

    /// <summary>The killer's head off his view now: degrees to his left (right: minus) and above (below: minus).</summary>
    static (double Left, double Up)? Angles(CCSPlayerController me, CCSPlayerController? killer)
    {
        var (mp, kp) = (me.PlayerPawn.Value, killer?.PlayerPawn.Value);
        if (mp?.AbsOrigin is not { } e || kp?.AbsOrigin is not { } k) return null;
        double dx = k.X - e.X, dy = k.Y - e.Y;
        var dz = (double)k.Z + Eye(kp) - e.Z - Eye(mp);
        var wantYaw = Math.Atan2(dy, dx) * 180 / Math.PI;
        var wantPitch = -Math.Atan2(dz, Math.Sqrt(dx * dx + dy * dy)) * 180 / Math.PI;  // pitch: down is plus
        return (((wantYaw - mp.EyeAngles.Y) % 360 + 540) % 360 - 180, mp.EyeAngles.X - wantPitch);
    }

    static float Eye(CCSPlayerPawn p) => p.ViewOffset?.Z is > 0 and var z ? z : EyeZ;

    /// <summary>The row's cue fields.</summary>
    Dictionary<string, object?> CueRow() => new()
    {
        ["cue_speed"] = _cueSpeed, ["cue_off_deg"] = _cueOff, ["shot_off_deg"] = _shotOff,
    };
}
