// NadeDrill: an edge landing with a big aim error gets help sized to that error (review 1797771266:
// on the HE "CT B Site HE From B Window(Ninja)" 4 edge landings came 9.3°, 9.7°, 10.7° and 2.6° off,
// help_level null each time; he had only the fix text and went 1° further the wrong way after "aim
// 9.7° HIGHER"). A landed throw graded "edge" (Edge.cs; not shown, not target_suspect, not a retest)
// that leaves the spot on, err = hypot(dpitch, dyaw) (the row's rounded values), is helped like a
// miss of that size (Help.cs): from FarDeg (12°) the next try is on the exact angles (the level and
// view "learn", then the marks; no picture, no retest queued), from Bias.Small (6°) the aim for 1 s
// (the level "fade", the view "nudge") when the ladder's next try would be blind or test (with the
// marks or the fading marks he keeps those: never less help). Its streak starts again, as on a miss,
// but it is no miss: no MissRun (the 3-misses-in-a-row skip), no Misses. The row's "help_level" says
// which. The HUD budget: no new line, the result's "Next: ..." (Tally.Next) names the help.
// coach.nadeedgehelp mirrors it; the self-test's copy (Test) is thrown exact, TestDeg off in its
// view on its first try.
namespace NadeDrill;

public static class EdgeHelp
{
    public const string Test = " (edge aim)";   // the self-test's copy (coach.nadeedgehelp.stage)
    public const float TestDeg = 8f;              // the bot's view off in yaw on that copy's first try

    /// <summary>The help after an edge landing with [dpitch, dyaw] when the ladder's next try is at
    /// `level`: "learn" from FarDeg, "fade" from Bias.Small at blind or test, else null.</summary>
    public static string? Of(double? dpitch, double? dyaw, string level)
    {
        if (dpitch is not { } p || dyaw is not { } y) return null;
        var err = Math.Sqrt(p * p + y * y);
        return err >= Help.FarDeg ? "learn" : err >= Bias.Small && level is "blind" or "test" ? "fade" : null;
    }
}

public sealed partial class Tally
{
    /// <summary>After an edge landing's Record: the next try gets `help` (Brief on "fade"), its streak 0.</summary>
    public void EdgeHelped(string help) => (Level, Brief, Streak) = (help, help == "fade", 0);
}

public sealed partial class NadeDrill
{
    /// <summary>Help.cs Helped's: an edge landing far off sets the next try's help (_help, the row's help_level).</summary>
    void EdgeHelped(Dictionary<string, object?> row)
    {
        if (_tally is not { Try: > 0, Retesting: false } t || row["landed"] is not true || row.GetValueOrDefault("grade") as string != "edge"
            || row["shown"] is not false || row["suspect"] is not false || row["retest"] is not false
            || EdgeHelp.Of(row["dpitch"] as double?, row["dyaw"] as double?, t.Level) is not { } h) return;
        _help = h;
        t.EdgeHelped(h);
        _d.Trace($"edge help: {h}, the next try {t.Level}");
    }

    /// <summary>Self-test: the bot's view off on the edge copy's first try, and on Exact.cs's (its throw is exact).</summary>
    float TestEdgeAim(Spot s) => _tally is not { Try: 0, Retesting: false } ? 0f : s.Label.EndsWith(EdgeHelp.Test) ? EdgeHelp.TestDeg : s.ExactTest ? Exact.TestDeg : 0f;
}
