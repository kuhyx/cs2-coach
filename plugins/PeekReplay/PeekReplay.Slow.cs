// PeekReplay: a late sighting counts as unseen for the marks, idea 1797684198-1 (review 1797684198: Upper Tunnel
// vs Bombsite B, AK vs AWP, ran out at 12.02 s twice with no shot from him; the bot saw him at 11.89 s on one and
// never on the other, so neither was timeout_unseen and no marks showed; the next rep he was lost without a shot).
// Builds on the marks of idea 1797596495-1 (PeekReplay.Hint.cs). For the marks rule (Model.cs Progress.Record's
// `unseen`) a timeout_noshot whose bot first saw him LateS or less before its end (row "saw_t" > "secs" - LateS,
// both as the row rounds them) or never ("saw_t" null) counts as a timeout_unseen. On a spot whose killer had an
// AWP or a Scout (Expose.cs Snipers) a rep with no shot from him ends SlowExtraS after the recorded death instead
// of RepExtraS (every recorded path is 4 s: 6 s, not 12), "timeout_slow", told "Time: no shot in 6 s" in place of
// the timeout's line; it counts as unseen too, so its spot's next 2 reps show where the AWP stands. Every row logs
// "slow_s": that cut-off, seconds into the replay (less a Prep), on such a spot, else null (coach.peekslow).
// Self-test (its session has no AWP spot): once a staged smoke was useful (Angle.cs), the next rep staged for
// nothing else ends timeout_slow TestSlowS in if the bot playing me has not shot by then, until one did.
using CounterStrikeSharp.API;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string TimeoutSlow = "timeout_slow";
    const float LateS = 0.5f;        // the bot saw him this close to a timeout_noshot's end: unseen for the marks
    const float SlowExtraS = 2f;     // AWP or Scout spot: a rep with no shot from him ends this long after the recorded death
    const float TestSlowS = 1f;      // self-test: the staged rep's cut-off
    float? _slowRep;                 // the rep (its _repStart) _testSlow is for
    bool _testSlow, _testSlowed;     // self-test: this rep is the staged slow rep; one ended timeout_slow

    /// <summary>A new rep (its first look after Place): whether the self-test stages it (after every other staging).</summary>
    void SyncSlow()
    {
        if (_slowRep == _repStart) return;
        SyncAngle();  // and through it Fight, Nades, Miss, Burst, Expose
        _slowRep = _repStart;
        _testSlow = _d.Test && !TestAfk && !_testPush && !_testSpray && !_testSwap && !_testFollow && !_testExpose && !_testBurst && !_testMiss && !_testNade && !_testFight && !_testSmoke && _testSmoked && !_testSlowed;
    }

    /// <summary>The rep's slow cut-off (seconds into the replay): an AWP or Scout spot's, the staged rep's, else null.</summary>
    float? SlowCut(Spot s)
    {
        SyncSlow();
        return _testSlow ? TestSlowS : Snipers.Contains(s.Killer.Weapon) ? _timing.Cap(s, SlowExtraS) : null;
    }

    /// <summary>Every tick of a rep: no shot from him by the cut-off ends it (Timeout: timeout_slow).</summary>
    bool Slow(float now) => Current is { } s && _shots == 0 && SlowCut(s) is { } cut && RepSince(now) > cut;

    /// <summary>The result of a rep that ran out (not away): timeout_slow, or none.</summary>
    string? SlowTimeout(float now)
    {
        if (!Slow(now)) return null;
        _testSlowed |= _testSlow;
        return TimeoutSlow;
    }

    /// <summary>For the marks rule: he never got to the fight (Model.cs Progress.Record's `unseen`).</summary>
    bool Unseen(string result) => result is "timeout_unseen" or TimeoutSlow
        || result == "timeout_noshot" && (RepT(_botSawGt) is not { } saw || saw > Math.Round(Server.CurrentTime - _repStart, 2) - LateS);

    /// <summary>The row's "slow_s".</summary>
    double? SlowS() => Current is { } s && SlowCut(s) is { } cut ? Math.Round(cut, 2) : null;

    string SlowText() => $"Time: no shot in {Math.Round(Server.CurrentTime - _repStart):0} s";
}
