// PeekReplay: the whole burst is scored, not just the first shot, idea 1797709033583-0 (round review
// 1797709033583, round 7: still at 15 u/s for a first shot 0.17 s before the P90's, then he moved while
// still shooting and lost; FirstStop judges only the first shot, so that rep read as a clean stop).
// Every shot of the rep logs his speed (Game.Speed, next to _shotAt). The row: "shot_speeds", "burst_moving"
// (shots after the first over the spot's Limit) and "max_burst_speed" (the fastest of them, null: none).
// A loss ("lost"), or a win that isn't head first or one shot, with burst_moving >= BurstMovingMax is
// "moved_burst": a loss in Progress.Record, the flash's result line "STOPPED, THEN MOVED: 3 shots on the
// move, hold still for the burst". won_moving, won_exposed, spray_miss, pistol_spam and no_followup keep
// their own result. On a pistol spot under PistolFarU the flash's stop line lists his shots' speeds instead.
// Idea 1797709033592-0: any other win with a shot after the first over the limit (burst_moving 1+, head first
// included) is "won_moving_followup": not counted, not a loss, so it doesn't clear the spot; the result line says
// "shot 3 on the move (140 u/s): stay still for the whole burst". The row adds "moving_shots" (= burst_moving)
// and "first_moving_shot_n" (1-based, null: none).
// Self-test: once a rep ended won_exposed (PeekReplay.Expose.cs), the next rep staged for nothing else is
// the burst rep: the bot playing me is pushed sideways (unslowed, Push) after its first shot and its hits are told body,
// until one ended moved_burst; its row says "test_burst" (coach.peekburst).
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string MovedBurst = "moved_burst";
    const string WonFollowup = "won_moving_followup";
    const int BurstMovingMax = 2;   // this many shots after the first on the move: the burst moved

    readonly List<float> _shotSpeed = new();  // his speed at each shot this rep
    float? _burstRep;     // the rep (its _repStart) the speeds are for
    bool _testBurst;      // self-test: this rep is the burst rep
    bool _testBursted;    // self-test: a rep ended moved_burst

    /// <summary>A new rep (its first look after Place): no shots yet, and whether the self-test stages it.</summary>
    void SyncBurst()
    {
        if (_burstRep == _repStart) return;
        SyncExpose();
        _burstRep = _repStart;
        _shotSpeed.Clear();
        _testBurst = _d.Test && !TestAfk && !_testPush && !_testSpray && !_testSwap && !_testFollow && !_testExpose && _testExposed && !_testBursted;
    }

    /// <summary>His shot (OnFire): its speed.</summary>
    void BurstShot(CCSPlayerController me)
    {
        SyncBurst();
        _shotSpeed.Add(Game.Speed(me));
    }

    /// <summary>Self-test, every tick: the burst rep's bot playing me moves once it fired its first shot (Push: in the
    /// e2e of 2026-12-19 both burst reps on Long A slid at 0 to 21 u/s, the killer's hits slowing him).</summary>
    void TestBurstPush(CCSPlayerController me)
    {
        SyncBurst();
        if (_testBurst && _shotSpeed.Count > 0) Push(me);
    }

    /// <summary>The shots after the first over the limit.</summary>
    public static int BurstMoving(IReadOnlyList<float> speeds, float limit) => speeds.Skip(1).Count(v => v > limit);

    /// <summary>The rep's result with the burst judged: a loss, or a win not head first, that moved.</summary>
    string Burst(string result, bool clean)
    {
        SyncBurst();
        if (!_d.On("burst") || result != "lost" && result != "won" || Current is not { } s) return result;
        var n = BurstMoving(_shotSpeed, Limit(s));
        if (n < BurstMovingMax || result == "won" && clean) return result == "won" && n > 0 ? WonFollowup : result;
        _d.Trace($"burst moved: {n} shots after the first over {Limit(s)} u/s");
        _testBursted |= _testBurst;  // the staged rep only: another rep that moved left it unplayed (e2e, 2026-12-22)
        return MovedBurst;
    }

    /// <summary>Self-test: the burst rep's first hit is told body, so its win is no head-first one.</summary>
    bool TestBurstBody()
    {
        SyncBurst();
        return _testBurst;
    }

    /// <summary>The row's burst fields.</summary>
    Dictionary<string, object?> BurstRow()
    {
        SyncBurst();
        var lim = Current is { } s ? Limit(s) : DefaultLimit;
        var after = _shotSpeed.Skip(1).ToList();
        var row = new Dictionary<string, object?>
        {
            ["shot_speeds"] = _shotSpeed.Select(v => Math.Round(v, 1)).ToList(), ["burst_moving"] = BurstMoving(_shotSpeed, lim),
            ["max_burst_speed"] = after.Count > 0 ? Math.Round(after.Max(), 1) : null,
            ["moving_shots"] = BurstMoving(_shotSpeed, lim), ["first_moving_shot_n"] = _shotSpeed.Count > 1 && _shotSpeed.FindIndex(1, v => v > lim) is >= 0 and var k ? k + 1 : null,
        };
        if (_d.Test) row["test_burst"] = _testBurst;
        return row;
    }

    /// <summary>The flash's headline for a won_moving_followup (Told): the first shot after the first that moved.</summary>
    string FollowupText()
    {
        var lim = Current is { } s ? Limit(s) : DefaultLimit;
        var i = _shotSpeed.FindIndex(1, v => v > lim);
        return $"shot {i + 1} on the move ({(i < 0 ? 0 : _shotSpeed[i]):0} u/s): stay still for the whole burst";
    }

    /// <summary>The flash's headline for a moved_burst (Told).</summary>
    string BurstHead() => $"STOPPED, THEN MOVED: {BurstMoving(_shotSpeed, Current is { } s ? Limit(s) : DefaultLimit)} shots on the move, hold still for the burst";

    /// <summary>The flash's stop line on a pistol spot under PistolFarU: his shots' speeds (null: StopText's own).</summary>
    string? BurstText() => Current is { } s && _shotSpeed.Count > 1 && IsPistol(s.Me.Weapon.Replace("weapon_", "")) && _dist < PistolFarU
        ? $"\nshots at {string.Join(" / ", _shotSpeed.Select(v => $"{v:0}"))} u/s (still: under {Limit(s):0})" : null;
}
