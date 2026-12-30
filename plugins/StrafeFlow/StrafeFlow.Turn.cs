// StrafeFlow: the sides alternate once the lead stops (review 1798649965: after his 5 lead stops he
// kept running A, D was only 11 of 40 stops, and the first D stops after a row of A runs were LET GO
// 203, LATE 94 and LET GO 219). At his own pace, after the lead (without one: from the first judged
// stop) only a run from the side opposite his last judged stop is judged, whenever he makes it; a run
// from the same side is skipped as the lead's are (Lead.cs: no row; Saved.Wrong counts them). Short and
// skipped runs do not change the side due. HUD budget: after a skip the one sentence is "NOW D" or
// "NOW A", over the roll prompt, until he runs that way at speed or a result comes. Each self row says
// "switched" (its side differs from the last judged stop's), "wrong_side" (runs skipped so far) and
// "now_big" (the NOW words that were on screen since the last stop); coach.strafeflowside scores them.
using DrillCore;

namespace StrafeFlow;

public sealed partial class Saved
{
    public int Last { get; set; }   // self pace: the last judged stop's side (+1 D, -1 A, 0 none yet)
    public int Wrong { get; set; }  // runs from the same side as that stop, after the lead: not judged
}

public sealed partial class StrafeFlow
{
    bool _wrong;      // his last skip was after the lead: NOW and the side due on screen
    string? _nowBig;  // those words as the screen held them

    /// <summary>The side due: +1 D, -1 A, 0 any (cue pace, or no judged stop and no lead).</summary>
    int Turn(Session s) => !Self(s) ? 0 : Lead(s) ? (s.LeadSide == "D" ? 1 : -1) : -_n.Last;

    /// <summary>His run is from a side he is not judged on now.</summary>
    bool Other(Session s) => Turn(s) is var due && due != 0 && _run != due;

    /// <summary>The NOW words after a skipped same-side run; null once he runs the side due at speed (his
    /// counter tap alone already turns _run that way, so the speed counts too).</summary>
    string? Now(Session s)
    {
        var due = Turn(s);
        if (!_wrong || Lead(s) || due == 0) return null;
        if (_run != due || _peak < SyncPeak * s.Top) return due > 0 ? "NOW D" : "NOW A";
        _nowBig = ScreenText.Entity is { Enabled: true } t ? t.MessageText : null;
        _wrong = false;
        return null;
    }

    /// <summary>A self row's switch and skipped runs; its side is the last judged one from here.</summary>
    void TurnRow(Dictionary<string, object?> row)
    {
        if (row["pace"] is not "self") return;
        var side = row["dir"] is "D" ? 1 : -1;
        row["switched"] = _n.Last == -side;
        row["wrong_side"] = _n.Wrong;
        row["now_big"] = _nowBig;
        (_n.Last, _wrong, _nowBig) = (side, false, null);
    }
}
