// The wait's "Aim toward" (idea 1797865499-2) and "Look left as you walk" (idea 1798831481-4), Model.Aim.cs: entering
// Wait (StartRep, after Hint), a rep on such a spot says it on the HUD where "Your mate is about to go down" was (Big.cs
// HudBody); the walk's sentence first. Not on a hinted or P250 rep: their line stays. The angles go to his console; the
// row logs "aim" (the place it said, else null), "look" (left|right, else null) and "saw_yaw_deg" (the killer's head
// beside his view when the line opened, Seen.cs, degrees, + to his left; null: no line).
using CounterStrikeSharp.API.Core;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    string? _aim;    // this rep's wait says "Aim toward <_aim>"
    string? _walkSide;  // this rep's wait says "Look <_walkSide> as you walk"
    float? _sawYaw;  // the killer beside his view when the line opened, + left

    void Aim()
    {
        _sawYaw = null;
        var own = _hint || _scaffold;
        _walkSide = own ? null : _progress?.LookSide();
        _aim = own || _walkSide != null ? null : _progress?.AimPlace();
        if (_walkSide != null) _d.Console($"Look {_walkSide} as you walk: as the line opened he was {Beside(_progress!.LastYaw(0))} of your view, before that {Beside(_progress.LastYaw(1))}");
        if (_aim != null) _d.Console($"Aim toward {_aim}: its last 2 reps started {_progress!.LastOff(0):0}° and {_progress.LastOff(1):0}° off the killer's head");
    }

    static string Beside(float yaw) => $"{MathF.Abs(yaw):0}° {(yaw > 0 ? "left" : "right")}";

    /// <summary>The killer beside his view now, degrees, + to his left (null: no pawn).</summary>
    static float? YawOff(CCSPlayerController me, CCSPlayerController? killer)
    {
        if (me.PlayerPawn.Value is not { AbsOrigin: { } e } mp || killer?.PlayerPawn.Value?.AbsOrigin is not { } k) return null;
        return MathF.Round(AimOff(MathF.Atan2(k.Y - e.Y, k.X - e.X) * 180f / MathF.PI, mp.EyeAngles.Y), 1);
    }
}
