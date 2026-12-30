// The rhythm before a tap-and-click rep (idea 1798650748-2): the tick (StrafeDrill.Cue.cs) plays when he can shoot, a
// median 47 ms after his tap; to a COUNTER's 150 ms that leaves about 100 ms, less than anyone needs to react to a sound
// (his median from tick to shot was 261 ms). It can confirm the timing, not teach it. So he hears the timing first: in
// the pause before a tap rep the tick's own click plays twice, to him alone: his tap, then his shot, RhythmLeadMs under
// the click level (StrafeDrill.Level.cs) apart: 300 ms at level 350, 100 ms at 150. The pair plays two times, over
// before the rep starts. Nothing new on the screen; one line on his console when it starts, changes or stops. The tick
// during the rep stays.
// It stops once RhythmNeed of his last RhythmWindow tap reps were inside the level now: a real tap (or a COUNTER) at most
// that long before a first shot not on the move. A level that steps down can bring it back. Those reps are kept over a
// hot reload (Saved.RhythmLast).
// It plays before the opening's tap reps and before those that come back (StrafeDrill.TapBack.cs), a block's first too. Only
// a pause between two reps has it: the session's first rep has none before it, F6 and F7 start the next at once, and a
// hot reload cuts the pause it lands in.
// The tap rep's row has "rhythm_ms": the ms between the clicks he heard, as played, to a server tick (null: none before
// this rep). The clicks go by OnTick, each at the tick nearest its time.
// Self-test: off after TestRhythmNeed of the last TestRhythmWindow; the pause before such a rep has its full length.
using CounterStrikeSharp.API;

namespace StrafeDrill;

public sealed partial class Tally
{
    List<int?> _rhythmLast = new();  // the last tap reps: ms from a real tap to the shot (null: none, or on the move)

    /// <summary>A tap rep ended.</summary>
    public void RhythmPlayed(int? ms, int window)
    {
        _rhythmLast.Add(ms);
        if (_rhythmLast.Count > window) _rhythmLast.RemoveAt(0);
    }

    /// <summary>How many of them were inside `level` ms.</summary>
    public int RhythmInside(int level) => _rhythmLast.Count(ms => ms <= level);
}

public sealed partial class StrafeDrill
{
    public const int RhythmWindow = 10, RhythmNeed = 8;
    const int TestRhythmWindow = 3, TestRhythmNeed = 1;
    const int RhythmLeadMs = 50;       // the clicks are this much closer than the level
    const int RhythmClicks = 4;        // tap, shot, tap, shot
    const float RhythmAtS = 0.7f;      // the first pair, this long after the last rep's shot: its bang is over
    const float RhythmEveryS = 0.9f;   // the second pair, this long after the first: over by 1.9 s of PauseS

    int _rhythmN = RhythmClicks;  // the clicks of this pause played so far (RhythmClicks: all, or none to play)
    int _rhythmGap;               // ms between the two clicks of a pair
    int? _rhythmSaid;             // the gap his console said last (0: off)
    float _rhythmFrom, _rhythmTap;  // when the first pair is due; when the last pair's first click played
    int? _rhythmMs;               // the row's

    (int Window, int Need) RhythmRule => _d.Test ? (TestRhythmWindow, TestRhythmNeed) : (RhythmWindow, RhythmNeed);

    /// <summary>This pause still has clicks to play.</summary>
    bool RhythmDue => _rhythmN < RhythmClicks;

    /// <summary>EndRep, the pause starts: the rhythm for the next rep, if it is a tap rep and he needs it.</summary>
    void RhythmStart()
    {
        (_rhythmMs, _rhythmN) = (null, RhythmClicks);
        if (TapNext() == null || Level is not (> 0 and var level)) return;
        var inside = _tally!.RhythmInside(level);
        _rhythmGap = inside < RhythmRule.Need ? level - RhythmLeadMs : 0;
        if (_rhythmGap != (_rhythmSaid ?? 0))
            _d.Console(_rhythmGap > 0 ? $"two clicks before the next rep: your tap, then your shot, {_rhythmGap} ms apart"
                : $"no more clicks before a rep: {inside} of your last {RhythmRule.Window} tap reps were inside {level} ms");
        _rhythmSaid = _rhythmGap;
        if (_rhythmGap > 0) (_rhythmN, _rhythmFrom) = (0, Server.CurrentTime + RhythmAtS);
    }

    /// <summary>OnTick: the click that is due, at the tick nearest its time.</summary>
    void Rhythm()
    {
        if (!RhythmDue || _phase != Phase.Pause || _d.Me() is not { } me) return;
        var (now, shot) = (Server.CurrentTime, _rhythmN % 2 == 1);
        var due = shot ? _rhythmTap + _rhythmGap / 1000f : _rhythmFrom + _rhythmN / 2 * RhythmEveryS;
        if (now < due - Server.TickInterval / 2) return;
        if (!PlayClick(me))
        {
            _rhythmN = RhythmClicks;
            _d.Trace($"rhythm {CueSound}: not played");
            return;
        }
        _rhythmN++;
        if (!shot) _rhythmTap = now;
        else if (!RhythmDue) _rhythmMs = (int)MathF.Round((now - _rhythmTap) * 1000);
    }

    /// <summary>The rep row's field; the tap rep is counted here (once).</summary>
    Dictionary<string, object?> RhythmRow()
    {
        if (!_tapRep || _tally == null) return new();
        var real = _speed <= Current?.Limit && _stop != "moving" && (_stop == "counter" || _clickReal);
        _tally.RhythmPlayed(real ? (int?)_tapMs : null, RhythmRule.Window);
        return new() { ["rhythm_ms"] = _rhythmMs };
    }
}
