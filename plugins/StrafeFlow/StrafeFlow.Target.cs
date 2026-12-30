// StrafeFlow: a gap target that steps down, so 0 % still shows progress (review 1797772732: his streak
// was 0 for all 40 stops and the score 0.0, so nothing told him whether a gap of 62 ms was better than
// 109 ms). Self pace only. The session's "gap_target" (coach.strafeflowtarget: his last self-paced
// session's median gap minus 15 ms, at least GapGreenMs; 0: none) is the gap to beat: a self stop whose
// gap_ms (Gap.cs) is at most the target is a hit (Saved.Hits); after TargetRun hits in a row the target
// drops TargetStep ms, never under GapGreenMs (79 > 64 > 49 > 34 > 32). A miss or a let-go (no tap)
// starts the run over. Clean, the streak and the gate are as they were.
// HUD budget / one sentence: no new line, the result line's sentence ends with the target, "LATE 62
// ✓79" on a hit, "✗79" on a miss (a let-go: no mark). No mark once the stop's target is GapGreenMs, the
// roll itself (review 1798649965: from stop 12 on every STREAK had ✓32 and every LATE ✗32, the mark only
// repeated the word): "STREAK 3", "LATE 47". Each self stop row says "gap_target"
// (the target it was judged against; null: none), "gap_hit" and "said" (that result line); the end row
// "gap_target_start", "gap_target_end" and "gap_hits".
using System.Text.Json.Serialization;

namespace StrafeFlow;

public sealed partial class Session
{
    [JsonPropertyName("gap_target")] public int GapTarget { get; set; }  // the gap to beat at first (0: none)
}

public sealed partial class Saved
{
    public int Target { get; set; }  // the gap to beat now (0: not set yet)
    public int Hits { get; set; }    // stops whose gap beat it
    public int HitRun { get; set; }  // hits in a row since the last step down
}

public sealed partial class StrafeFlow
{
    const int TargetRun = 5;    // hits in a row that step it down
    const int TargetStep = 15;  // each step down, ms

    int? _aim;   // the judged self stop's target (null: none)
    bool? _hit;  // and whether its gap beat it

    /// <summary>A self stop's gap against the target: the hit, the step down, and the mark for the result line.</summary>
    string Aimed(int? gap)
    {
        (_aim, _hit) = (null, null);
        if (_d.Session is not { GapTarget: > 0 } s) return "";
        if (_n.Target == 0) _n.Target = s.GapTarget;
        var aim = _n.Target;
        var hit = gap <= aim;  // a let-go (no gap): no hit
        (_aim, _hit) = (aim, hit);
        _n.HitRun = hit ? _n.HitRun + 1 : 0;
        if (hit) _n.Hits++;
        if (_n.HitRun >= TargetRun) (_n.Target, _n.HitRun) = (Math.Max(GapGreenMs, aim - TargetStep), 0);
        return gap is null || aim == GapGreenMs ? "" : hit ? $" ✓{aim}" : $" ✗{aim}";
    }

    /// <summary>The self stop row's target, hit and result line.</summary>
    void AimRow(Dictionary<string, object?> row)
    {
        row["gap_target"] = _aim;
        row["gap_hit"] = _hit;
        row["said"] = _last;
    }

    /// <summary>The end row's target at the start and the end, and the hits.</summary>
    Dictionary<string, object?> AimEnd(Dictionary<string, object?> row)
    {
        if (_d.Session is not { GapTarget: > 0 } s) return row;
        row["gap_target_start"] = s.GapTarget;
        row["gap_target_end"] = _n.Target == 0 ? s.GapTarget : _n.Target;
        row["gap_hits"] = _n.Hits;
        return row;
    }
}
