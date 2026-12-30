// NadeDrill: a knife-edge lineup leaves the session that finds it (review 1798458821: "A Short From Outside Long"
// was tagged fragile on its 11th throw and then got 13 more, 24 of the session's 79; its landed and missed aims were
// 0.1° apart, so those reps could teach him nothing). Before this the tag (KnifeBack.cs) only told the NEXT plan to
// serve another way to the landing (coach.nadefragile). Now the throw that is itself a knife-edge miss (Knife.cs), of
// a lineup with Knife.N of them, is its last one this session: its retest and comeback are unqueued and the next
// lineup is up (Tally.Remove and Skip, as !skip does). Not on the tag alone: replayed on his 24 real sessions
// (1171 throws, 6 tagged lineups), three got the tag on a LANDING (KnifeBack.cs counts near misses from before it),
// where "bad lineup" reads as a lie, and two of those he then passed; they go on, and leave at their next knife-edge
// miss. In-range misses alone (Fragile.cs) drop nothing: his feet may explain those. A lineup whose mark just moved to
// a safer aim is no longer Edge and stays, and so does the last one left.
// It is no lineup he failed: a knife-edge miss moves no rung and no score (Knife.cs), and coach.nadebad takes an
// earlier missed first throw of it out of the gate's first throws. Unlike !skip it is not written to skipped.jsonl
// (a skip there is for good): the next plan decides by the tag. Kept across a hot reload (Tally.Keep.cs).
// HUD budget / one sentence: "BOUNCED 219", then "Bad lineup, next one" in its place, where the fix would be.
// Its row logs "dropped": true; coach.nadebad checks it.
namespace NadeDrill;

public sealed partial class Tally
{
    readonly HashSet<int> _bad = new();   // dropped as knife-edge

    /// <summary>The lineup he is on leaves the session, its retest and comeback too, and the next one is up; false: it is the last one left.</summary>
    public bool DropBad()
    {
        var i = Current;
        if (!Remove(i)) return false;   // Gone.cs
        _bad.Add(i);
        Skip();
        return true;
    }

    void LoadBad(int[]? bad)
    {
        foreach (var i in bad ?? Array.Empty<int>()) if (Remove(i)) _bad.Add(i);
        if (Gone(Current)) Skip();
    }
}

public sealed partial class NadeDrill
{
    public const string BadWords = "Bad lineup, next one";
    bool _dropped;   // this throw was its lineup's last one

    /// <summary>Proved's last: the row's "dropped"; a knife-edge miss of a lineup with Knife.N of them drops it.</summary>
    void BadLineup(Dictionary<string, object?> row, KnifeLog log, Spot s)
    {
        row["dropped"] = _dropped = row["knife_edge"] is true && log.Edge && _tally?.DropBad() == true;
        if (_dropped) _d.Console($"{s.Label}: a knife-edge lineup, dropped for this session: no retest, not counted against you");
    }

    /// <summary>BigResult's: what comes next, and a dropped lineup's second sentence.</summary>
    string BadNext(string help) => _dropped ? "\nNext lineup" : help;
    string[] BadSaid(string[] said) => _dropped && said.Length > 0 ? new[] { said[0], BadWords } : said;

    const string BadTest = " (bad lineup) (learn)";   // coach.nadebad.BAD
    /// <summary>Self-test: once landed from its mark, the staged lineup's smoke goes TestOffDeg off with the view on the mark.</summary>
    bool TestBad(Spot s) => s.Label.EndsWith(BadTest) && !_shown && _tally is { Retesting: false } && KnifeOf(s.Label).Known;
}
