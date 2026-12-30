// NadeDrill: a learn throw with the wrong click or a mouse that moved isn't a learned picture
// (review 1797711069: spot 4, CT A Car Bottom, click "left": the exact-angles throw was a right click
// with 32.2° of yaw drift, it landed 16 u off by luck, and the first blind throw missed by 823 u).
// A shown throw (the exact angles: a stage-learn spot's first try, a big miss's, a comeback's, F8)
// whose click is not the lineup's (a lineup with no click, or a throw with none read, never
// counts) or whose mouse moved more than VoidDeg (Drift.cs) says "WRONG: RIGHT click / mouse moved
// 32°" and "again, left click, hands off the mouse", takes the result's place on the HUD, and logs
// "learn_void": true. Tally.Void repeats it: no try, no level moves (Tally.Record), at most MaxVoids
// in a row, the next goes on as it is (a lineup whose click is wrong in its file must not trap him).
// coach.nadeplan.stage counts none toward its learn landings; coach.nadelearnvoid checks the self-test.
// A jump on a lineup with none, or his feet off the spot, voids it too: LearnStill.cs.
// A void only for its drift that landed centred is his own picture's candidate (OwnPic.cs).
namespace NadeDrill;

public sealed partial class Tally
{
    public const int MaxVoids = 2;   // repeats in a row, then the throw goes on as a learn throw
    int _voids;
    bool _again;

    /// <summary>Before Record: a void learn throw (`bad`) is repeated (true) up to MaxVoids in a row.</summary>
    public bool Void(bool bad)
    {
        _again = bad && _voids < MaxVoids;
        _voids = _again ? _voids + 1 : 0;
        return _again;
    }

    /// <summary>Record's early exit for a repeated learn throw: it counts as a throw, nothing else.</summary>
    bool VoidThrow()
    {
        if (!_again) return false;
        _again = false;
        if (Retesting) RowWhy = _mixing ? MixWhy : _comeback ? LeftOnMisses : LandedWithMarks;
        return true;
    }
}

public sealed partial class NadeDrill
{
    public const float VoidDeg = 5f;   // degrees of drift in either axis

    /// <summary>The WRONG text of a shown throw with the wrong click or a drifted mouse (else null), and
    /// whether the throw is repeated (Tally.Void).</summary>
    (string? Text, bool Again) LearnVoid(Spot s, float? dist)
    {
        var wrong = new List<string>();
        if (_shown && _clickName != null && s.Click != null && _clickName != s.Click && Release.Name(_clickName) is { } nm)
            wrong.Add(nm[..^6].ToUpper() + nm[^6..]);   // "RIGHT click"
        if (StillVoid(s, wrong.Count > 0) is { } still)   // LearnStill.cs: a jump, his feet off the spot
        {
            OwnRepeat(s, false);   // OwnPic.cs: no candidate of his
            return (still, _tally!.Void(true));
        }
        var moved = _shown && _drift is { } d ? MathF.Max(MathF.Abs(d[0]), MathF.Abs(d[1])) : 0f;
        var drift = moved > VoidDeg && wrong.Count == 0;
        if (OwnRepeat(s, drift && dist <= s.Radius)) return (null, _tally!.Void(false));   // OwnPic.cs: his own picture
        if (moved > VoidDeg) wrong.Add($"mouse moved {moved:0}°");
        if (wrong.Count == 0) return (null, _tally!.Void(false));
        var again = Release.Name(s.Click) is { } c ? $"again, {c}, hands off the mouse" : "again, hands off the mouse";
        var v = _tally!.Void(true);
        return ((drift ? OwnSave(s, v, dist) : null) ?? $"WRONG: {string.Join(" / ", wrong)}\n{again}", v);
    }

    /// <summary>The result's HUD text: `bad` (a void learn throw) in place of the result line, else the
    /// result with its note and "(shown)" (his own picture's: OwnPic.Mine); then `help`.</summary>
    string ResultText(string how, bool landed, float? dist, string help, string? bad)
    {
        if (bad != null) return bad + (_ownTry != null ? "" : help);   // OwnPic.cs: one sentence
        if (_ownPic) return OwnPic.Mine + help;
        if (_wrongLine is { } w) return w + help;   // WrongCall.cs: in place of the result
        if (_rushText is { } rush) return rush + help;   // Rush.cs: in place of the result
        var line = how == "stuck" ? "STUCK"
            : Word(landed, GradeDist(landed, dist))   // SelfFlash.cs, Centre.cs
              + (Note(landed) is { Length: > 0 } n ? $"\n{n}" : "");
        return TechLead(line, landed || how == "stuck") + (_shown ? " (shown)" : "") + help;   // TechSwitch.cs
    }
}
