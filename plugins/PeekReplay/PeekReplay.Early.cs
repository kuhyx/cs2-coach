// PeekReplay: the first bullet from 400 u with a rifle, and a shot before the head showed, idea 1797710777-3
// (review 1797710777: on spot 4 at 575 to 590 u he missed 4 of 4 bullets in 2 reps; one first shot came 0.13 s
// before the bot was visible, the other 0.205 s after sight with the crosshair up and right of the head;
// idea 1797684756-3 traced the first bullet only from 1200 u, so these misses got no fix).
// - Range (PeekReplay.FirstOff.cs): a rifle's first bullet is traced from FirstOffMid (400 u), a pistol's from
//   FirstOffLong (1200 u: a pistol's spread at 400 u is not the aim's). The rows keep first_off and the per-spot
//   running mean first_avg, which the review names a bias from (coach.peekearly).
// - "early_s": his first shot's game time before his first sight of the head (sight_gt less shot_gt, 2 places),
//   when it is over EarlyMinS (the sight and the shot are 1 tick apart at most then) and within EarlyMaxS (a shot
//   seconds before the sight was fired at something else); else null.
// HUD budget (CLAUDE.md): no new line, no flash. On a rep with no hit at all ("lost", "spray_miss",
// "timeout_missed") the existing result headline is "SHOT 0.13 s BEFORE HE SHOWED: wait for the head" in place of
// FirstOff.cs's "LOST, first bullet 9 u HIGH, 4 u LEFT" (the bullet flew at a head that was not there: its offset
// says nothing), so the offset headline is for the reps that fired after the sight. A rep with a hit keeps its own.
namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float FirstOffMid = 400f;   // a rifle's first shot from this far or more is traced
    const float EarlyMinS = 0.03f;    // a shot this much before the sight is early (not the same tick's order)
    const float EarlyMaxS = 1.0f;     // ...and not more: that shot was not at him

    /// <summary>The distance from which this rep's first bullet is traced (FirstOffShot): any in the self-test.</summary>
    float FirstOffFrom() => _d.Test ? 0f : Current is { } s && IsPistol(s.Me.Weapon.Replace("weapon_", "")) ? FirstOffLong : FirstOffMid;

    /// <summary>His first shot came before his first sight of the head: by how long, seconds; else null.</summary>
    double? EarlyS => !OnKiller && _sightGt is { } a && _shotGt is { } b && a - b is > EarlyMinS and <= EarlyMaxS ? Math.Round(a - b, 2) : null;

    /// <summary>The row's field (SightRow).</summary>
    Dictionary<string, object?> EarlyRow() => new() { ["early_s"] = EarlyS };

    /// <summary>The headline of a rep with no hit at all whose first shot was early (Told, before FirstOffTold).</summary>
    string? EarlyTold(string result) =>
        _myHits == 0 && EarlyS is { } e && result is "lost" or SprayMiss or "timeout_missed" ? $"SHOT {e:0.00} s BEFORE HE SHOWED: wait for the head" : null;
}
