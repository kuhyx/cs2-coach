// NadeDrill: the yellow aim cross of a lineup aimed at the ground stays in sight (review 1797711069:
// CT A Car Bottom flash, aimed 28.6° down at plain ground behind the car; "it shows NO MARK"). The
// cross was drawn AimDist (200 u) along the lineup's angles from his eye: aimed that far down, 200 u
// is under the floor (his eye 64 u up meets the floor at 134 u), so it was hidden on every view.
// Now it goes where the line of the angles is still GroundClear above the floor under his feet
// (the plugin has no ray trace: the floor is the spot's own height), as big to his eye as before:
// any point on that line is the same picture. A lineup aimed over GroundPitch down says so in the
// HUD's word for its view ("MARKS: cross on the ground" in place of "MARKS", "MARKS FOR 3 S: ..."), not on a line of its own.
using System.Drawing;
using Vector3 = System.Numerics.Vector3;
using DrillCore;

namespace NadeDrill;

public sealed partial class Spot
{
    public const float AimDist = 200f, AimSize = 14f, GroundClear = 10f, GroundPitch = 25f;

    /// <summary>Aimed more than GroundPitch below the horizon (pitch + is down).</summary>
    public bool Ground => Ang is { Length: 2 } a && a[0] > GroundPitch;

    /// <summary>How far along its angles the aim cross goes: AimDist, or short of the floor.</summary>
    public float AimAt()
    {
        var down = Ang is { Length: 2 } a ? MathF.Sin(a[0] * MathF.PI / 180f) : 0f;
        return down * AimDist > Eye - GroundClear ? MathF.Max(1f, (Eye - GroundClear) / down) : AimDist;
    }

    /// <summary>The view's HUD word, on a ground-aimed lineup with its marks: where the cross is.</summary>
    public string OnGround(string word) => Ground && word.StartsWith("MARKS") ? word + ": cross on the ground" : word;
}

public sealed partial class NadeDrill
{
    /// <summary>The aim cross (a ring and a red dot), `scale` x its size, where his eye sees it on the lineup's angles.</summary>
    static void AimCross(Spot s, Color ring, float scale = 1f)
    {
        if (s.Pos is not { Length: 3 } q || s.AimPoint(s.AimAt()) is not { } a) return;
        var (aim, eye, k) = (new Vector3(a[0], a[1], a[2]), new Vector3(q[0], q[1], q[2] + s.Eye), s.AimAt() / Spot.AimDist);
        Marks.Text(aim, eye, "\u25CB", ring, Spot.AimSize * scale * k);   // a ring (Arial's white circle)
        if (scale == 1f) Marks.Text(aim, eye, "+", Color.Red, 5f * k);
    }
}
