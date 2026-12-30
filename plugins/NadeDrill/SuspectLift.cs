// NadeDrill: "target suspect" (Release.cs) is lifted as soon as a throw of his lands within
// SuspectLift.Near of the target: his own burst proves the target right. Without it CT Spawn from
// Tetris stayed suspect for all 13 throws of session 1798456034, its pass and its blind retest
// (6.7 u) too, though his 3rd throw burst 3.9 u off; coach.nadesuspect.reached() knew the rule
// only at the next plan. From that throw on the spot's rows say "suspect": false, that one
// "suspect_cleared": true too (coach.nadelift reads rows the same way); it and every later one
// count. Kept across a hot reload and a resume.
namespace NadeDrill;

public static class SuspectLift
{
    public const float Near = 20f;   // units: coach.nadesuspect.NEAR

    public static bool Lifts(bool suspect, bool landed, float? dist, float near = Near) => suspect && landed && dist <= near;

    public static bool RuleOk() => Lifts(true, true, 3.9f) && !Lifts(true, true, 44.5f) && !Lifts(true, false, 3.9f)
        && !Lifts(true, true, null) && !Lifts(false, true, 3.9f);
}

public sealed partial class Tally
{
    readonly HashSet<int> _lifted = new();   // spots no longer suspect this session

    public void LiftSpot(int i) => _lifted.Add(i);
    public IReadOnlyCollection<int> LiftedSpots => _lifted;
    void LoadLifted(int[]? k) => _lifted.UnionWith((k ?? Array.Empty<int>()).Where(i => i >= 0 && i < _spots));
}

public sealed partial class NadeDrill
{
    // coach.nadelift.TEST: the bot's exact throw rests 34.8 u off, inside the ring but past Near
    const string LiftTest = " (suspect lifted) (learn)";
    bool _cleared;   // this throw lifted its spot's "suspect"

    /// <summary>EndThrow's: lifts the spot when this throw proves its target; returns `landed`.</summary>
    bool Lift(Spot s, bool landed, float? dist)
    {
        var near = _d.Test && s.Label.EndsWith(LiftTest) && SuspectLift.RuleOk() ? s.Radius : SuspectLift.Near;
        _cleared = SuspectLift.Lifts(s.TargetSuspect, landed, dist, near);
        if (_cleared)
        {
            s.TargetSuspect = false;
            _tally!.LiftSpot(_tally.Current);
            _d.Console($"{s.Label}: you landed {dist:0} u off, so the target is right: it counts from this throw");
        }
        return landed;
    }

    /// <summary>A hot reload or a resume: the lifted spots count again.</summary>
    void SyncLifted(Session s)
    {
        foreach (var i in _tally!.LiftedSpots.Where(i => i < s.Spots.Count)) s.Spots[i].TargetSuspect = false;
    }
}
