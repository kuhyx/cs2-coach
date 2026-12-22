// The wait's "Aim toward <place>" (idea 1797865499-2; review 1797865499: Short Stairs started about 60 degrees off on
// nearly every rep for six laps, Bombsite B up to 84 degrees off on lap 6, and cue_off_deg was logged but never said).
// From lap 2 on, a spot whose last 2 counted reps had cue_off_deg over AimOffDeg (45) has its wait sentence "Aim toward
// Extended A" (its killer place, Places) in place of "Your mate is about to go down" (TradeDrill.Aim.cs, Big.cs). No
// cue_off_deg (-1) counts as not over. Kept across a hot reload. Plain C#, as Model.cs; coach.tradeaim replays it.
namespace TradeDrill;

public sealed partial class Progress
{
    public const float AimOffDeg = 45f;
    public const int AimLap = 2;
    /// <summary>Per spot, the cue_off_deg of its last 2 counted reps (newest first, -1: none): index 2 * spot, 2 * spot + 1.</summary>
    public readonly float[] CueOffs;

    void NoteCue(int i, float? off)
    {
        CueOffs[2 * i + 1] = CueOffs[2 * i];
        CueOffs[2 * i] = off ?? -1f;
    }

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
