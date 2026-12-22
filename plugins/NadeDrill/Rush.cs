// NadeDrill: a rushed throw is no aim error, and no new rep in the last seconds (review 1797759620:
// 3 of 10 flash misses were 27.5° off after 1.86 s, 18° off after 1.5 s and 57° off after 3.0 s; the
// last two came in the final 20 s of the block, each blinded him 3.5 and 5 s). A miss released under Rush.Secs
// after its start with an aim error over Rush.Deg (hypot(dpitch, dyaw)) is rushed (Secs was 3.2
// until kuhy, 2026-12-20: "OVER 3 SECONDS? thats crazy, I would expect a rushed flash to be i dunno
// maybe 1 second at most"; a throw that landed is never rushed, however fast: "who cares how much
// time I took to throw them if I did them correctly and hit the spot"): its row says
// "rush": true, and it is no part of his aim anywhere: not his blind throws (Bias.cs: no bias line, no
// "NEW PICTURE"), not a lineup's misses or landed aims (SameMiss.cs: no SAME MISS, Edge.cs); the rows
// of an older session with it are skipped on load. The HUD's result line says it in place of the
// result's text (the drill's one result line, no new line): "RUSHED: 0.8 s on the spot, 18° off: set
// the crosshair, then click". A new rep with under Rush.MinLeftS on the clock does not start: the
// session ends "timeup" and the HUD's first line says "time up" (in place of "Done").
// Self-test: a staged spot (coach.naderush) throws 0.55 s in, always 20° off on a first or later try
// (not a shown or retest one); the bot's other throws come at 0.7 s, so the test's Rush.TestSecs is 0.65 s.
using DrillCore;

namespace NadeDrill;

public static class Rush
{
    public const float Secs = 1f, Deg = 12f, MinLeftS = 20f, TestSecs = 0.65f;
    public const string Test = " (rushed)";   // the staged spot's label ends so (coach.naderush.RUSH)

    /// <summary>A MISS released `secs` after the start with `aim` ([dpitch, dyaw]) over Deg off. A throw
    /// that landed is never rushed, however fast (kuhy, 2026-12-20).</summary>
    public static bool Is(double secs, float[]? aim, bool test, bool landed) =>
        !landed && aim is { } a && secs < (test ? TestSecs : Secs) && MathF.Sqrt(a[0] * a[0] + a[1] * a[1]) > Deg;

    public static string Text(double secs, float[] aim) =>
        $"RUSHED: {secs:0.0} s on the spot, {MathF.Sqrt(aim[0] * aim[0] + aim[1] * aim[1]):0}° off: set the crosshair, then click";

    /// <summary>Is a results.jsonl row of a rushed throw?</summary>
    public static bool Row(System.Text.Json.JsonElement r) =>
        r.ValueKind == System.Text.Json.JsonValueKind.Object && r.TryGetProperty("rush", out var x) && x.ValueKind == System.Text.Json.JsonValueKind.True;
}

public sealed partial class NadeDrill
{
    string? _rushText;       // this throw's RUSHED line (null: not rushed)
    bool _timeUp;            // the session ended for want of time to start a rep

    /// <summary>The row's "rush" (see the file); the RUSHED line for the result.</summary>
    bool Hasty(Dictionary<string, object?> row, float[]? aim, bool landed)
    {
        var secs = row["secs"] is double d ? d : double.MaxValue;
        var rush = Rush.Is(secs, aim, _d.Test, landed);
        _rushText = rush ? Rush.Text(secs, aim!) : null;
        row["rush"] = rush;
        return rush;
    }

    /// <summary>StartRep's first check: under MinLeftS left, no new rep, the session ends (true).</summary>
    bool NoTimeFor()
    {
        if (_phase == Phase.Done || _d.Started == null || _d.SecondsLeft() >= Rush.MinLeftS) return false;
        _d.Trace($"time up: {_d.SecondsLeft():0} s left, no new rep");
        _timeUp = true;
        Finish("timeup");
        return true;
    }

    string DoneHud() => $"{(_timeUp ? "Time up" : "Done")}: {_tally!.Score}";   // one sentence (NadeDrill.Big.cs)

    // self-test: the staged spot's throws
    bool TestHasty(Spot s) => s.Label.EndsWith(Rush.Test) && !_shown && _tally is { Retesting: false };

    void TestStart(Spot s) =>
        AddTimer(s.Label.EndsWith(Rush.Test) ? 0.55f : TestThrowS, () => TestThrow(s), CounterStrikeSharp.API.Modules.Timers.TimerFlags.STOP_ON_MAPCHANGE);
}
