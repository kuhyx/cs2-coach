// NadeDrill: a passed lineup's blind retest counts, and the end of the session is for those
// (review 1798457114: 8 new lineups, so every first throw was a shown one and the session scored
// nothing, while three blind retests of lineups he had passed, 2 of 3 landed, counted for nothing;
// the last 45 s went to a new lineup with two passed ones still waiting). A plain retest (Retest.cs;
// no comeback, no lap rep) of a lineup passed this session, with Others or more other lineups thrown
// since his last throw at it, is a counted first throw, as a lap rep is (Promote.cs: "first": true,
// "retest": false, "promoted": true, its "retest_why" stays "landed_with_marks"). With CloseS or less
// left (a third of a session under 9 minutes) a new visit takes a passed lineup's waiting retest first,
// with no wait; a new lineup only when none waits. The time left is Drill.SecondsLeft (the coach's
// count of his minutes, else the kept clock), read at each visit: nothing to keep over a hot reload.
// The throw order and the passed lineups are kept (Tally.Kept). Rows: "others", "closing", "left_s" (both
// as the rep started). coach.nadeclosing mirrors it.
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed partial class Session
{
    /// <summary>The self-test's: its end starts this many seconds in, whatever its minutes (0: CloseS left).</summary>
    [JsonPropertyName("close_at")] public double CloseAt { get; set; }
}

public sealed partial class Tally
{
    public const int Others = 2;         // other lineups thrown between: the retest is a test of his memory
    public const double CloseS = 180;    // the session's end, for the waiting retests

    List<int> _order = new();            // the lineups thrown at, each once, the last one last
    HashSet<int> _passed = new();        // passed this session

    /// <summary>The last Rep()'s: other lineups thrown since his last throw at this one (null: no retest).</summary>
    public int? RowOthers { get; private set; }

    /// <summary>A throw at `i` that was not void: the last one thrown at.</summary>
    void Thrown(int i, bool passed = false)
    {
        _order.Remove(i);
        _order.Add(i);
        if (passed) _passed.Add(i);
    }

    /// <summary>How many other lineups he threw since his last throw at `i` (0: never thrown).</summary>
    public int Between(int i) => _order.IndexOf(i) is var at && at < 0 ? 0 : _order.Count - 1 - at;

    /// <summary>Passed this session (a state kept by an older build has only the ones moved up).</summary>
    public bool HasPassed(int i) => _passed.Contains(i) || _up.ContainsKey(i);

    /// <summary>This visit is a plain retest that counts.</summary>
    bool CountedRetest => Retesting && !_comeback && !_lapRetest && !_mixing && HasPassed(Current) && Between(Current) >= Others;

    /// <summary>The end of a session of `minutes` with `left` s left (`at`: Session.CloseAt).</summary>
    public static bool Closing(double minutes, double left, double at = 0) =>
        left <= (at > 0 ? minutes * 60 - at : Math.Min(CloseS, minutes * 60 / 3));

    /// <summary>At the end: the first waiting retest of a passed lineup (null: none).</summary>
    Due? CloseDue() => _due.FirstOrDefault(d => !d.Comeback && !d.Lap && HasPassed(d.Spot));

    void LoadOrder(int[]? order, int[]? passed)
    {
        _order = (order ?? Array.Empty<int>()).Where(i => i >= 0 && i < _spots).Distinct().ToList();
        _passed = (passed ?? Array.Empty<int>()).Where(i => i >= 0 && i < _spots).ToHashSet();
    }
}

public sealed partial class NadeDrill
{
    bool _closing;   // this rep started at the session's end
    double _leftS;   // the seconds left then

    bool ClosingNow(Session s)
    {
        _leftS = _d.SecondsLeft();
        return _closing = _d.Started != null && Tally.Closing(s.Minutes, _leftS, s.CloseAt);
    }

    /// <summary>The row's "others", "closing" and "left_s".</summary>
    void ClosingRow(Dictionary<string, object?> row) =>
        (row["others"], row["closing"], row["left_s"]) = (_tally?.RowOthers, _closing, Math.Round(_leftS));
}
