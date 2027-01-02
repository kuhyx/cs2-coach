// PeekReplay: after a missed AWP or Scout shot he gets off the angle, idea 1797709033584-0 (round review
// 1797709033584, round 5: his first AWP shot missed while he was still, 29 u/s, and on him, 0.3° off; he held
// the same angle and was killed 3.16 s later). Builds on idea 1797601184-2 (PeekReplay.Expose.cs): its clock sums
// his time in the killer's view, it does not punish staying on the angle he just missed from.
// On a spot whose gun is an AWP or a Scout (Snipers), his shot starts a clock (a later shot doesn't restart it);
// a hit on the bot told after it (OnHurt's _myHits; its player_hurt comes after the shot's weapon_fire) stops
// it. If the killer sees him (Game.Spotted(me, bot)) MissS or more after that shot, before he was out of the
// killer's view CoverS in a row, the rep ends "stayed_after_miss": a loss
// (Progress.Record: the hints' and the jitter's losses in a row), never counted, and the flash's result line
// (Told, the HUD budget: no new line) says "MISSED: off the angle, re-peek elsewhere". CoverS out of view, he is
// off the angle: the clock stops and a re-peek is free (a new miss starts it again).
// Every row: "miss_to_cover_s", from a miss to the start of his first CoverS out of the killer's view after it
// (the rep's first such; null: no sniper spot, no miss, or he never got to cover).
// Self-test (its session has no sniper spot): once a rep ended moved_burst (PeekReplay.Burst.cs), the next rep
// staged for nothing else counts as a sniper spot, its hits are not told (TestNoHit, no spray_miss either) and
// the bot has TestSprayHp, until one ended stayed_after_miss; its row says "test_miss" (coach.peekmiss).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string StayedAfterMiss = "stayed_after_miss";
    const float MissS = 0.5f;    // still in the killer's view this long after a miss: the rep is lost
    const float CoverS = 1.0f;   // out of his view this long in a row: off the angle, a re-peek is free

    float? _missRep;       // the rep (its _repStart) the clock below is for
    float? _missAt;        // his shot that started the clock, no hit since and not in cover yet (null: no clock)
    int _missHits;         // _myHits at that shot
    float? _hiddenSince;   // out of the killer's view since (null: in view)
    double? _missCoverS;   // the row's miss_to_cover_s
    bool _testMiss;        // self-test: this rep counts as a sniper spot, its hits not told
    bool _testStayed;      // self-test: a rep ended stayed_after_miss

    /// <summary>A new rep (its first look after Place): no clock, and whether the self-test stages it.</summary>
    void SyncMiss()
    {
        if (_missRep == _repStart) return;
        SyncBurst();
        _missRep = _repStart;
        _missAt = _hiddenSince = null;
        _missCoverS = null;
        _testMiss = _d.Test && !TestAfk && !_testPush && !_testSpray && !_testSwap && !_testFollow && !_testExpose && !_testBurst && _testBursted && !_testStayed;
        if (!_testMiss || _d.Bot()?.PlayerPawn.Value is not { } pawn) return;
        pawn.Health = TestSprayHp;  // self-test: his hits, not told, never kill
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
    }

    /// <summary>Self-test: this rep is the staged miss rep (TestNoHit, Sprayed).</summary>
    bool TestMiss
    {
        get
        {
            SyncMiss();
            return _testMiss;
        }
    }

    /// <summary>His shot (FirstShot, every shot): on a sniper spot the clock starts, if none runs (not at the other man).</summary>
    void MissShot(Spot s, float now)
    {
        SyncMiss();
        if (!_d.On("stay_after_miss") || _missAt != null || AtOtherMan || !Snipers.Contains(s.Me.Weapon) && !_testMiss) return;
        _missAt = now;
        _missHits = _myHits;
        _hiddenSince = null;
    }

    /// <summary>Every tick of a rep: true if it ended stayed_after_miss (in the killer's view after a miss).</summary>
    bool Stayed(CCSPlayerController me, CCSPlayerController bot, float now)
    {
        SyncMiss();
        if (_missAt is not { } at || _myHits > _missHits)
        {
            _missAt = null;  // no miss, or it hit
            return false;
        }
        if (!Game.Spotted(me, bot))
        {
            var hid = _hiddenSince ??= now;
            if (now - hid < CoverS) return false;
            _missCoverS ??= Math.Round(hid - at, 2);
            _missAt = null;  // off the angle: a re-peek is free
            return false;
        }
        _hiddenSince = null;
        if (now - at < MissS) return false;
        _d.Trace($"stayed after a miss: in his view {now - at:0.00} s after it, never {CoverS} s out of it");
        _testStayed |= _testMiss;
        EndRep(StayedAfterMiss);
        return true;
    }

    /// <summary>The rep's result is a loss (Progress.Record's lost: the hints and the jitter's losses in a row).</summary>
    static bool Loss(string r) => r is "lost" or SprayMiss or PistolSpam or NoFollowup or HeldLoss or WonSlow or MovedBurst or StayedAfterMiss or MovingAgain;

    /// <summary>The row's miss fields (EndRep).</summary>
    Dictionary<string, object?> MissRow()
    {
        SyncMiss();
        var row = new Dictionary<string, object?> { ["miss_to_cover_s"] = _missCoverS };
        if (_d.Test) row["test_miss"] = _testMiss;
        return row;
    }
}
