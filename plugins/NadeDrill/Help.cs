// NadeDrill: help that matches the size of the miss (review 1797596074: a 3.7° miss on spot 1 and
// a 44.3° miss on spot 2 both got the full marks next). After a counted miss (a first throw, not
// shown, not target_suspect) that leaves the spot on, its error at the release, err = hypot(dpitch,
// dyaw) (Bias.cs, the row's rounded values), picks the next try's help, the row's "help_level":
// - "fade": err < NearDeg and the burst within NearRings x the ring's radius, a near miss: no
//   picture, the next try (the level "fade") only the yellow aim mark for NudgeS, no stand pillar,
//   no run line, his own aim (the view "nudge", the HUD "AIM FOR 1 S"); landed twice, the test.
// - "learn": err > FarDeg, there was no picture to remember: the picture (Picture.cs), then the
//   next try on the exact angles with every mark (the level and view "learn", shown: it counts
//   nowhere), then the marks; the spot is queued for a retest (Retest.cs).
// - "hints": the rest (a stuck one, no burst), the marks as before.
using CounterStrikeSharp.API;

namespace NadeDrill;

public static class Help
{
    public const float NearDeg = 6f, FarDeg = 20f, NearRings = 3f;

    /// <summary>The help after a counted miss with [dpitch, dyaw] (null: no throw), its burst `dist`
    /// from the target (null: none) and the spot's ring `radius`.</summary>
    public static string Level(double? dpitch, double? dyaw, double? dist, float radius)
    {
        if (dpitch is not { } p || dyaw is not { } y) return "hints";
        var err = Math.Sqrt(p * p + y * y);
        return err > FarDeg ? "learn" : err < NearDeg && dist <= NearRings * radius ? "fade" : "hints";
    }
}

public sealed partial class Tally
{
    /// <summary>This "fade" is a near miss's: only the aim, for NudgeS (Tally.View: "nudge").</summary>
    public bool Brief { get; private set; }

    /// <summary>After a counted miss's Record (its level now "hints"): the help Help.Level picked.</summary>
    public void Helped(string help, float now)
    {
        if (help == "hints") return;
        (Level, Brief) = (help, help == "fade");
        if (help == "learn") QueueRetest(Current, now);
    }
}

public sealed partial class NadeDrill
{
    const float NudgeS = 1f;   // a near miss's next try: the aim mark this long
    string? _help;             // this throw's help_level (null: none), for After (Picture.cs)

    /// <summary>The marks' timer: fade's run and aim gone after FadeS, nudge's aim after NudgeS.</summary>
    float? Fades => _view switch { "fade" => FadeS, "nudge" => NudgeS, _ => null };

    /// <summary>The row's "help_level" on a counted miss that leaves the spot on (else null), and the
    /// next try's level set by it.</summary>
    void Helped(Dictionary<string, object?> row)
    {
        _help = null;
        if (_tally is { Try: > 0, Retesting: false } t && Current is { } s && row["first"] is true && row["shown"] is false
            && row["suspect"] is false && row["landed"] is false)
        {
            _help = Help.Level(row["dpitch"] as double?, row["dyaw"] as double?, row["dist"] as double?, s.Radius);
            t.Helped(_help, Server.CurrentTime);
        }
        row["help_level"] = _help;
        Comeback(row);   // Comeback.cs: retest_why; a bounced run's next try on the exact angles
    }
}
