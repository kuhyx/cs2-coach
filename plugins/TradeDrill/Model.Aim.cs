// The wait's "Aim toward <place>" (idea 1797865499-2; review 1797865499: Short Stairs started about 60 degrees off on
// nearly every rep for six laps, Bombsite B up to 84 degrees off on lap 6, and cue_off_deg was logged but never said).
// From lap 2 on, a spot whose last 2 counted reps had cue_off_deg over AimOffDeg (45) has its wait sentence "Aim toward
// Extended A" (its killer place, Places) in place of "Your mate is about to go down" (TradeDrill.Aim.cs, Big.cs). No
// cue_off_deg (-1) counts as not over.
// "Look left as you walk" / "Look right as you walk" (idea 1798831481-4; review 1798831481: at Bombsite A he starts
// 8-43 degrees off, so nothing was said, and on 19 of 22 reps the line to the killer opened 49-60 degrees beside his
// view, 1.3 s before his first shot). It goes by the killer's side of his view when the line opens (saw_yaw_deg, + left;
// pitch is not in it): from lap 2, a spot whose last 2 counted reps with a line had him over LookOffDeg (30) on one side
// says so, in place of "Aim toward", until 2 in a row have him under LookDoneDeg (15). A rep with no line adds nothing.
// Both kept across a hot reload. Plain C#, as Model.cs; coach.tradeaim replays them.
namespace TradeDrill;

public sealed partial class Progress
{
    public const float AimOffDeg = 45f, LookOffDeg = 30f, LookDoneDeg = 15f;
    public const int AimLap = 2;
    /// <summary>Per spot, the cue_off_deg of its last 2 counted reps (newest first, -1: none): index 2 * spot, 2 * spot + 1.</summary>
    public readonly float[] CueOffs;
    float[]? _looks;
    /// <summary>Per spot, 3 from 3 * spot: the saw_yaw_deg of its last 2 counted reps with a line (newest first), and
    /// the side its wait says (1 left, -1 right, 0 none).</summary>
    public float[] Looks => _looks ??= new float[3 * Count];

    void NoteCue(int i, float? off)
    {
        CueOffs[2 * i + 1] = CueOffs[2 * i];
        CueOffs[2 * i] = off ?? -1f;
    }

    /// <summary>The current spot's counted rep: where the killer was beside his view when the line opened (null: never).</summary>
    public void NoteSight(float? yaw)
    {
        if (yaw is not { } y || Count == 0) return;
        var (l, i) = (Looks, 3 * Current);
        (l[i + 1], l[i]) = (l[i], y);
        float a = l[i], b = l[i + 1];
        if (a > LookOffDeg && b > LookOffDeg) l[i + 2] = 1;
        else if (a < -LookOffDeg && b < -LookOffDeg) l[i + 2] = -1;
        else if (MathF.Abs(a) < LookDoneDeg && MathF.Abs(b) < LookDoneDeg) l[i + 2] = 0;
    }

    /// <summary>The current spot has a side to look to, said from lap AimLap.</summary>
    public bool Looking => Count > 0 && Looks[3 * Current + 2] != 0;

    /// <summary>"left" or "right" for the current spot's wait "Look left as you walk", or null.</summary>
    public string? LookSide() => !Looking || Lap < AimLap ? null : Looks[3 * Current + 2] > 0 ? "left" : "right";

    /// <summary>The saw_yaw_deg of the current spot's last rep with a line (k 0) or the one before (k 1).</summary>
    public float LastYaw(int k) => Looks[3 * Current + k];

    /// <summary>The killer's place for the current spot's wait "Aim toward", or null (the default line).</summary>
    public string? AimPlace()
    {
        var i = Current;
        if (Count == 0 || Lap < AimLap || Places[i] == "" || CueOffs[2 * i] <= AimOffDeg || CueOffs[2 * i + 1] <= AimOffDeg) return null;
        return Places[i];
    }

    /// <summary>The cue_off_deg of the current spot's last rep (k 0) or the one before (k 1), for the console.</summary>
    public float LastOff(int k) => CueOffs[2 * Current + k];
}
