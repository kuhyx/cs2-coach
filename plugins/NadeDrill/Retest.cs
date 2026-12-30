// NadeDrill: a spot that landed twice with help is thrown blind again later in the session
// (review 1797596074: each spot went blind miss -> marks land -> marks land -> next spot, never
// blind again; the session never tested whether he remembered the picture). Its hints landing
// twice (Tally.Record) queues a retest (QueueRetest, callable by any rule) that comes RetestAfter
// spots later, or RetestWaitS after it was queued once no other spot is left (a comeback
// ComebackWaitS; the wait's countdown and wait_s: Wait.cs). A retest is one
// throw, blind, from the spot (a passed one's after 2 other lineups counts: Closing.cs): else its row says "first": false, "retest": true, it counts toward no
// score (landed_of_5) and moves no level; coach.nadeplan.stage skips it (a blind-lap rep of a spot
// moved up a stage is a counted first throw instead, Promote.cs). The HUD's word for the
// view says "RETEST: blind" in place of "BLIND"; the review counts them apart, "retests 2/3".
using CounterStrikeSharp.API;

namespace NadeDrill;

public sealed partial class Tally
{
    public const int RetestAfter = 2;      // other spots between the queueing and the retest
    // no other spot left: this long after it was queued, at most (review 1797711069: a comeback
    // waited 90 s with a knife in his hand, "no flash no marks no nothing")
    public const float RetestWaitS = 30f, ComebackWaitS = 10f;

    /// <summary>A retest waiting: the spot, the Visits from which it is due, the game time queued.</summary>
    public sealed record Due(int Spot, int Visit, float At, bool Comeback = false, bool Lap = false);

    List<Due> _due = new();
    int _back;   // the spot the session goes on with after a retest

    /// <summary>This visit is a retest: one blind throw, no level, no score.</summary>
    public bool Retesting { get; private set; }
    public int Retests { get; private set; }
    public int RetestsLanded { get; private set; }
    /// <summary>This throw burst centred (Edge.cs): only then a retest counts as landed.</summary>
    public bool Centred { get; set; } = true;
    public int Waiting => _due.Count;

    /// <summary>Queue `spot` for a blind retest RetestAfter spots after this one (none twice).</summary>
    public bool QueueRetest(int spot, float now)
    {
        if (spot < 0 || spot >= _spots || _due.Any(d => d.Spot == spot)) return false;
        _due.Add(new Due(spot, Visits + 1 + RetestAfter, now));
        return true;
    }

    /// <summary>At a new visit: a due retest becomes the current spot (0); with none due and no
    /// other spot left (`ended`), the seconds until the first is (> 0); else -1, go on.</summary>
    public float TakeRetest(float now, bool ended, bool closing = false)
    {
        if (Retesting || Try > 0) return -1f;
        if (TakeMix()) return 0f;   // WrongAim.cs: two mixed-up lineups' turns first
        if (_due.Count == 0) return -1f;
        var due = (closing ? CloseDue() : null) ?? _due.FirstOrDefault(d => Visits >= d.Visit || ended && now - d.At >= WaitOf(d));
        if (due == null) return ended ? _due.Min(d => d.At + WaitOf(d) - now) : -1f;
        _due.Remove(due);
        (_back, Current, Retesting, Streak, MissRun, Misses, _comeback, _lapRetest) = (Current, due.Spot, true, 0, 0, 0, due.Comeback, due.Lap);
        Level = _comeback ? "learn" : "retest";   // a spot left on misses: learn -> hints -> blind (Comeback.cs)
        return 0f;
    }

    static float WaitOf(Due d) => d.Comeback ? ComebackWaitS : RetestWaitS;

    /// <summary>The retest due first once no other spot is left (Wait.cs's countdown), null: none.</summary>
    public Due? Soonest() => _due.MinBy(d => d.At + WaitOf(d));

    /// <summary>A retest's throw: a comeback's next rung (Comeback.cs), else counted apart and back
    /// to the spot the session was at.</summary>
    void RetestThrow(bool landed, bool shown, float now)
    {
        RowWhy = _mixing ? MixWhy : _comeback ? LeftOnMisses : MarksWhy();   // Clean.cs
        var at = Current;
        MixThrow(landed, shown, now);   // WrongAim.cs
        if (!ComebackStep()) RetestDone(landed, shown);
        Thrown(at);   // Closing.cs
    }

    void RetestDone(bool landed, bool shown)
    {
        _comeback = false;
        if (!_mixing) _edgeOut.Remove(Current);   // Clean.cs: its retest is done
        if (!shown && !PromotedRep) (Retests, RetestsLanded) = (Retests + 1, RetestsLanded + (landed && Centred ? 1 : 0));
        (Current, Retesting, _mixing, Try, Misses, MissRun, Level, Streak) = (_back, false, false, 0, 0, 0, "blind", 0);
    }

    bool Ended(int laps) => laps > 0 && Visits >= laps * _spots;

    /// <summary>Kept across a hot reload: the queue and a retest under way.</summary>
    public sealed record Kept(List<Due> Due, int Back, bool Retesting, int Retests, int RetestsLanded, bool Comeback = false, bool LapRetest = false,
        int[]? Order = null, int[]? Passed = null);   // Closing.cs
    Kept KeepRetests() => new(_due.ToList(), _back, Retesting, Retests, RetestsLanded, _comeback, _lapRetest, _order.ToArray(), _passed.ToArray());
    void LoadRetests(Kept? k)
    {
        if (k == null) return;
        LoadOrder(k.Order, k.Passed);
        (_due, _back, Retesting, Retests, RetestsLanded) = (k.Due.Where(d => d.Spot >= 0 && d.Spot < _spots).ToList(),
            Math.Clamp(k.Back, 0, _spots - 1), k.Retesting, k.Retests, k.RetestsLanded);
        (_comeback, _lapRetest) = (Retesting && k.Comeback, Retesting && k.LapRetest);   // a comeback's rung is the kept Level
        if (Retesting && !_comeback) Level = "retest";
    }
}

public sealed partial class NadeDrill
{
    /// <summary>The start flash's first line.</summary>
    string StartWord(Spot s) => Resumed() + (MixWord(s) ?? WeakHint() ?? (_tally!.Retesting && !_tally.PromotedRep ? (_view == "blind" ? "RETEST: blind" : "BACK: " + s.Hint(_view, false)) : _tally.Try > 0 ? "Again: " + s.Hint(_view, false)
        : RecallWord(s) is { } rw ? rw : _shown ? "New lineup: learn it on the exact angles" : s.TargetSuspect ? "Target suspect: this one does not count" : "This one counts"));   // Weak.cs

    /// <summary>The HUD's word for the view: a retest's blind throw says so ("RETEST: blind" for "BLIND").</summary>
    string HintOf(Spot s) => WeakHint() ?? (_tally is { Retesting: true, PromotedRep: false } && _view == "blind" && _phase != Phase.Flying
        ? "RETEST: blind" : s.Previewed(s.OnGround(s.Hint(_view, _phase == Phase.Flying))));   // Weak.cs, Ground.cs, Preview.cs

    /// <summary>At a new visit: the retest due, or a wait for one (true: StartRep waits).</summary>
    bool RetestWait()
    {
        if (_tally == null || _d.Session is not { } session) return false;
        var ended = session.Laps > 0 && _tally.Visits >= session.Laps * session.Spots.Count;
        var wait = _tally.TakeRetest(Server.CurrentTime, ended, ClosingNow(session));   // Closing.cs
        if (wait <= 0f)
        {
            Waited(wait == 0f);   // Wait.cs: the next row's wait_s
            return false;
        }
        WaitFor(wait);   // Wait.cs: the nade in his hand, the HUD's countdown
        _d.Trace($"retest due in {wait:0.0}s: wait");
        _phase = Phase.Pause;
        Later(wait);
        return true;
    }
}
