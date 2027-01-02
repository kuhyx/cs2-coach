// PeekReplay: no shot on an AWP or Scout spot ends the rep early, idea 1797684198-1 (review 1797684198: Upper
// Tunnel vs Bombsite B, AK vs AWP, ran out at 12.02 s twice with no shot from him). On a spot whose killer had an
// AWP or a Scout (Expose.cs Snipers) a rep with no shot from him ends SlowExtraS after the recorded death instead
// of RepExtraS (every recorded path is 4 s: 6 s, not 12), "timeout_slow", told "Time: no shot in 6 s" in place of
// the timeout's line. Every row logs "slow_s": that cut-off, seconds into the replay, on such a spot, else null
// (coach.peekslow).
// Self-test (its session has no AWP spot): once the two-bot rep logged its first target (Other.cs), the next rep staged for
// nothing else ends timeout_slow TestSlowS in if the bot playing me has not shot by then, until one did.
using CounterStrikeSharp.API;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string TimeoutSlow = "timeout_slow";
    const float SlowExtraS = 2f;     // AWP or Scout spot: a rep with no shot from him ends this long after the recorded death
    const float TestSlowS = 1f;      // self-test: the staged rep's cut-off
    float? _slowRep;                 // the rep (its _repStart) _testSlow is for
    bool _testSlow, _testSlowed;     // self-test: this rep is the staged slow rep; one ended timeout_slow

    /// <summary>A new rep (its first look after Place): whether the self-test stages it (after every other staging).</summary>
    void SyncSlow()
    {
        if (_slowRep == _repStart) return;
        SyncMiss();  // and through it Burst, Expose
        _slowRep = _repStart;
        _testSlow = _d.Test && !TestAfk && !_testPush && !_testSpray && !_testSwap && !_testFollow && !_testExpose && !_testBurst && !_testMiss && _testOthered && !_testSlowed;
    }

    /// <summary>The rep's slow cut-off (seconds into the replay): an AWP or Scout spot's, the staged rep's, else null.</summary>
    float? SlowCut(Spot s)
    {
        SyncSlow();
        if (!_d.On("slow_start")) return null;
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

    /// <summary>The row's "slow_s".</summary>
    double? SlowS() => Current is { } s && SlowCut(s) is { } cut ? Math.Round(cut, 2) : null;

    string SlowText() => $"Time: no shot in {Math.Round(Server.CurrentTime - _repStart):0} s";
}
