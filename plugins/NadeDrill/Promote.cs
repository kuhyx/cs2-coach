// NadeDrill: a lineup that passes moves up a stage in the same session, so the blind laps count
// (review 1797759620: all 119 lap reps were blind retests of lineups passed at "learn"; none was
// counted or served as a call, "first throws 0/5 needed" stayed on the HUD for 16 minutes while
// he landed 111 of 119). A spot passed at "learn" goes to "aim", one passed at "aim" to "call"
// (Spot.Stage, this session only). Its next blind-lap rep (Spare.cs) is a counted first throw:
// its row says "first": true, "retest": false, "promoted": true (and "retest_why": "lap"), it
// adds to the score's tests and first throws, one throw with no level (a miss sends nothing to
// the marks) and it never passes. At "aim" a land moves it to "call" (the lap after serves it
// from spawn: view "call", stage "call"); at "call" a miss sends it back to "aim", as
// coach.nadeplan.stage() does from the same rows. The HUD: the same two lines, the instruction
// says "BLIND" or "CALL: go there" where a retest said "RETEST: blind". Kept across a hot reload.
namespace NadeDrill;

public sealed partial class Tally
{
    Dictionary<int, string> _up = new();   // spots moved up this session -> their stage

    /// <summary>This visit is a blind-lap rep of a spot moved up, or a passed one's plain retest: a counted first throw.</summary>
    public bool PromotedRep => Retesting && _lapRetest && (_up.ContainsKey(Current) || WeakLap) || CountedRetest;   // Weak.cs, Closing.cs
    /// <summary>The last Rep()'s: the row's "promoted".</summary>
    public bool RowUp { get; private set; }

    /// <summary>This throw's (retest, promoted): a promoted rep is no retest.</summary>
    public (bool Retest, bool Up) Rep()
    {
        RowOthers = Retesting ? Between(Current) : null;   // Closing.cs
        return (Retesting && !PromotedRep, RowUp = !(RowWeak = WeakLap) && PromotedRep);
    }

    /// <summary>A promoted rep's throw counts as a first throw (and a test: `test`).</summary>
    void CountUp(bool counts, bool landed, bool test)
    {
        if (!PromotedRep || !counts) return;
        (_first, _firstLanded, _tests) = (_first + 1, _firstLanded + (landed ? 1 : 0), _tests + (test ? 1 : 0));
    }

    /// <summary>Spot `i` is at stage `st` this session.</summary>
    public void Raise(int i, string st) => _up[i] = st;
    public Dictionary<int, string> Raised() => new(_up);
    void LoadUp(Dictionary<int, string>? k) => _up = k?.Where(p => p.Key >= 0 && p.Key < _spots).ToDictionary(p => p.Key, p => p.Value) ?? new();

    /// <summary>This throw's view: blind and test are blind (a call-stage lineup's blind is the
    /// call, from spawn; a learn-stage one's first try is on the exact angles, not counted), hints
    /// and fade as they say; a promoted rep's by its stage.</summary>
    public string View(Spot s) => PairCall() ? "call" : Level switch
    {
        "blind" => s.Stage switch { "call" => "call", "learn" when Try == 0 => "learn", _ => "blind" },
        "retest" when PromotedRep && s.Stage == "call" => "call",
        "test" or "retest" => "blind", "fade" when Brief => "nudge", _ => Level,
    };
}

public sealed partial class NadeDrill
{
    /// <summary>After a throw's row: a spot passed moves up a stage; a promoted rep's land moves
    /// "aim" to "call", its miss at "call" back to "aim".</summary>
    void Promote(Spot s, int i, bool passed, bool up, bool landed)
    {
        var to = up ? (s.Stage == "aim" && landed ? "call" : s.Stage == "call" && !landed ? "aim" : null)
            : passed ? s.Stage switch { "learn" => "aim", "aim" => "call", _ => null } : null;
        if (to == null) return;
        s.Stage = to;
        _tally!.Raise(i, to);
        _d.Trace($"spot {i + 1} moves to {to}");
    }

    /// <summary>A hot reload or a resume: the spots moved up this session at their stage again.</summary>
    void SyncUp()
    {
        if (_tally == null || _d.Session is not { } s) return;
        foreach (var (i, st) in _tally.Raised().Where(p => p.Key < s.Spots.Count)) s.Spots[i].Stage = st;
        SyncLifted(s);   // SuspectLift.cs
    }
}
