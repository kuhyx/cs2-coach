// NadeDrill: an edge landing does not pass a lineup (review 1797577730: spot 4 "landed" 89.4 and
// 82.6 u off with a 90 u ring, two lands in a row, passed; a picture that only just hits the ring
// misses under match pressure). At blind or test the two lands in a row pass only if one of them
// burst centred (Edge.Centred); the second edge land in a row is held: the streak stays one short,
// one more blind try, the row's "edge_held" true. That try is the one added: a third edge land in a
// row moves the spot on unpassed ("edge_out" too) and queues a blind retest (Retest.cs) whose row
// says "retest_why": "edge". While the last land was on the edge the next blind throw's line says
// so, "Again blind, centred (1/2)" (the same line, its text only). Hints and fade climb on any
// landing, as before. coach.nadeclean mirrors it.
namespace NadeDrill;

public sealed partial class Tally
{
    public const string EdgeWhy = "edge";
    bool _lastCentred = true;   // the streak's last land burst centred (Edge.cs): read by the next one
    int _edges;                 // edge lands in a row at blind or test on this streak
    HashSet<int> _edgeOut = new();   // spots moved on on the edge: their retest's why

    /// <summary>This row's land was the second edge land in a row (or later) at blind or test: no pass.</summary>
    public bool EdgeHeld { get; private set; }

    /// <summary>This row's land was the third edge land in a row: the spot moves on, its retest queued.</summary>
    public bool EdgeOut => EdgeHeld && _edges > InARow;

    /// <summary>Record's new Streak after a throw (not shown): 0 on a miss; at blind or test held at
    /// InARow - 1 when neither this land nor the one before it burst centred.</summary>
    int Clean(bool landed, float now)
    {
        var before = Streak > 0 && _lastCentred;
        var blind = Level is "blind" or "test";
        _edges = landed && blind && !Centred ? (Streak > 0 ? _edges : 0) + 1 : 0;
        _lastCentred = landed && Centred;
        if (!landed) return 0;
        if (Streak + 1 >= InARow && blind && !Centred && !before)
        {
            EdgeHeld = true;
            if (EdgeOut && QueueRetest(Current, now)) _edgeOut.Add(Current);
            return InARow - 1;
        }
        return Streak + 1;
    }

    /// <summary>Next()'s at blind or test.</summary>
    string BlindNext() => Streak > 0 ? $"Again blind{(_lastCentred ? "" : ", centred")} ({Streak}/{InARow})" : Try == 0 ? "" : "Blind";

    /// <summary>A plain retest's "retest_why" (Retest.cs): a spot that moved on on the edge says so.</summary>
    string MarksWhy() => _edgeOut.Contains(Current) ? EdgeWhy : LandedWithMarks;

    /// <summary>Tally.Keep.cs: the edge run and the spots moved on on the edge, kept across a hot reload.</summary>
    void LoadEdge(int edges, int[]? spots) => (_edges, _edgeOut) = (edges, new(spots ?? Array.Empty<int>()));
}
