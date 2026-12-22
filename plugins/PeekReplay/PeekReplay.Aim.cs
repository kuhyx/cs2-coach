// PeekReplay: the height correction said before the rep (idea 1797866339-3; review 1797866339: Catwalk was 1.8 to
// 6.0° low on 9 of 9 reps, Upper Tunnel 2.5 to 7.1° high, and the bias word only took the result's place after a lost
// or body-first rep, so a slow or uncounted win taught nothing). Once a spot's last AimReps sight_dpitch are all off
// to one side and average AimOnDeg or more, the HUD's one sentence before its rep is "AIM HIGHER 4°" or
// "AIM LOWER 3°" in place of "Stop, head: n/2" (a stop-check or swing rep keeps its instruction), until they average
// under AimOffDeg to that side. Every sighted rep of the spot counts, a head hit too (that is what ends it), over all
// sessions on the map (results.jsonl, read by BiasStart). The values go to his console at the rep's end. Row:
// "aim_vals" (the values before this rep), "aim" (the degrees, + = too high; null: none), "aim_hud" (the sentence).
// The same in coach.peekaim.
namespace PeekReplay;

public sealed partial class PeekReplay
{
    const int AimReps = 3;                    // a spot's last reps read
    const double AimOnDeg = 2, AimOffDeg = 1;  // their mean: told from, until under
    Dictionary<string, (double[] Last, int Side)>? _aim;  // per spot; Side: +1 too high, -1 too low, 0 none

    void AimAdd(string label, double dpitch)
    {
        var (last, side) = _aim!.TryGetValue(label, out var a) ? a : (Array.Empty<double>(), 0);
        last = last.Append(dpitch).TakeLast(AimReps).ToArray();
        _aim[label] = (last, AimSide(last, side));
    }

    static int AimSide(double[] last, int side)
    {
        if (last.Length < AimReps) return 0;
        var mean = Math.Round(last.Average(), 2);
        if (side * mean < AimOffDeg) side = 0;
        return Math.Abs(mean) >= AimOnDeg && last.All(v => Math.Sign(v) == Math.Sign(mean)) ? Math.Sign(mean) : side;
    }

    /// <summary>The spot's correction in whole degrees (+ = too high), null with none.</summary>
    int? AimDeg(string label) => _aim != null && _aim.TryGetValue(label, out var a) && a.Side != 0
        ? (int)Math.Round(a.Last.Average(), MidpointRounding.AwayFromZero) : null;

    static string AimSentence(int deg) => $"AIM {(deg > 0 ? "LOWER" : "HIGHER")} {Math.Abs(deg)}°";

    /// <summary>The sentence before the current spot's rep (BigLine), else null.</summary>
    string? AimHud() => Current is { } s && AimDeg(s.Label) is { } d ? AimSentence(d) : null;

    /// <summary>The rep's row fields (EndRep, via SightRow): what was said before it, then the rep added.</summary>
    Dictionary<string, object?> AimRow(string label, string result)
    {
        var deg = AimDeg(label);
        var row = new Dictionary<string, object?>
        {
            ["aim_vals"] = _aim != null && _aim.TryGetValue(label, out var a) ? a.Last : Array.Empty<double>(),
            ["aim"] = deg,
            ["aim_hud"] = deg is { } d && CheckHud() == null && SwingHud() == null ? AimSentence(d) : null,
        };
        if (_aim == null || NoTry(result) || _sightDpitch is not { } p) return row;
        AimAdd(label, p);
        if (AimDeg(label) is { } next)
            _d.Console($"{label}: {AimSentence(next)}, your last {AimReps} crosshair heights here "
                + string.Join(" ", _aim[label].Last.Select(v => v.ToString("+0.0;-0.0;0.0"))) + "° (+ = too high)");
        return row;
    }
}
