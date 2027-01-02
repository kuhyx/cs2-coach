// PeekReplay: how he stopped for his first shot, idea 1797519465-5 (review 1797519465: his key log
// said 46.7 % release stops and 10 % moving, but nothing tied that to the reps, so nobody could tell
// whether the CZ loss or the body-first wins came from sliding stops). FirstStop.cs judges it (as
// StrafeDrill: counter, release, still or moving) against the spot's "limit" (coach.peekreplay.limit).
// A win whose first shot was on the move (FirstStop.Moving: moving, or released under 80 ms before it,
// idea 1797597201-0) doesn't clear the spot: its result is "won_moving", the HUD "WON, moving shot
// (142 u/s): not counted. Stop first".
// Self-test: until one is won on a shot over the limit (TestMoved), a rep's bot playing me is pushed sideways at TestPushV until its first
// shot, which is so on the move; that rep's first hit is told head (TestHead), so the e2e sees a
// head-first win on the move not counted. Every other rep's bot playing me is held still (no velocity on
// its replayed path, TestHold; in the fight none from his first sight of the bot to the rep's end, its whole
// burst: before it, it walks to find the killer; in the e2e of 2026-12-19 its strafing sprays missed and its
// body-first wins were moved_burst losses, so Bombsite B never cleared lap 1), so its first shot is "still" and
// a head-first win clears the spot, as kuhy's stopped shots should (bots strafe as they shoot, so in the
// e2e of 2026-12-18 every lap-2 win was won_moving and lap 2's runs were never seen).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float DefaultLimit = 78.2f;  // 230 u/s * 0.34: a gun coach.analyze does not list
    const float TestPushV = 250f;    // self-test: the pushed rep's sideways speed
    const string WonMoving = "won_moving";

    readonly FirstStop _first = new();
    bool _testPush, _testMoved;      // self-test: this rep is pushed; a pushed rep was won
    float? _pushedRep;  // self-test: the rep (its _repStart) Push last pushed in
    int _pushWay;       // self-test: Push's way, 90° steps from his side

    static float Limit(Spot s) => s.Limit > 0 ? s.Limit : DefaultLimit;
    bool Moving => _first.Moving && _d.On("moving");

    void ResetStop()
    {
        _first.Reset();
        _near.Reset();
        _nearShown = false;  // PeekReplay.Near.cs
        _testPush = _d.Test && !TestAfk && !_testMoved;
        ResetCheck();  // PeekReplay.StopCheck.cs
    }

    /// <summary>Every tick of a rep: his velocity, view and keys (FirstStop.Sample).</summary>
    void Sample(CCSPlayerController me, Spot s, PlayerButtons keys, float now)
    {
        if (_d.Test) TestBurstPush(me);  // PeekReplay.Burst.cs (first: it syncs _testBurst)
        if (_d.Test && _phase == Phase.Fight)  // self-test: on the move to its first shot, or held once it sees (its whole burst)
            if (_testPush) { if (_first.Speed == null) Push(me); }
            else if (_sightGt != null && !(_testBurst && _shotSpeed.Count > 0)) Game.Push(me, 0, 0);
        _near.Sample(keys, now);  // PeekReplay.Near.cs
        if (me.PlayerPawn.Value is not { AbsVelocity: { } v } pawn) return;
        _first.Sample(v.X, v.Y, pawn.EyeAngles.Y, keys, Limit(s), now);
    }

    /// <summary>His first shot of the rep: his speed and how he stopped.</summary>
    void FirstShot(CCSPlayerController me, Spot s, float now)
    {
        BurstShot(me);  // every shot's speed (PeekReplay.Burst.cs)
        FirstOffShot(me);  // the first bullet at long range (PeekReplay.FirstOff.cs)
        MissShot(s, now);  // an AWP or Scout shot starts the miss clock (PeekReplay.Miss.cs)
        if (_first.Fire(Game.Speed(me), Limit(s), now))
            _d.Trace($"first shot at {_first.Speed:0} u/s (limit {Limit(s)}): {_first.Class}, stop {_first.StopS * 1000:0} ms");
        NearShot(now);  // PeekReplay.Near.cs
    }

    /// <summary>Self-test: a pushed rep won on a shot over the limit ends the pushing. Not a release under
    /// 80 ms (won_moving too, but its row's "moving" is false, and the e2e wants a moving one: in two runs of
    /// 2026-12-18 the pushed bot slowed to fire, that win ended the pushing and the check failed).</summary>
    void TestMoved(bool won) => _testMoved |= _testPush && won && _first.Class == "moving";

    /// <summary>Self-test: the bot playing me's replayed pose; held still (no velocity) but on the pushed rep.</summary>
    Pose TestHold(Pose q) => _testPush ? q : q with { Vx = 0, Vy = 0 };

    /// <summary>Self-test: the bot playing me pushed sideways, so its first shot is on the move. On Long A (engaged on
    /// the killer's shot) pushed reps fired at 0 to 38 u/s, at Bombsite B at 250: the killer's hits slow him (tagging,
    /// VelocityModifier), so that is undone; still under half the push a tick on (a wall), it turns 90° (Burst.cs).</summary>
    void Push(CCSPlayerController me)
    {
        if (me.PlayerPawn.Value is not { } pawn) return;
        pawn.VelocityModifier = 1f;
        Utilities.SetStateChanged(pawn, "CCSPlayerPawn", "m_flVelocityModifier");
        if (_pushedRep == _repStart && Game.Speed(me) < TestPushV / 2) _pushWay = (_pushWay + 1) % 4;
        _pushedRep = _repStart;
        var r = (pawn.EyeAngles.Y + 90f * (1 + _pushWay)) * MathF.PI / 180f;
        Game.Push(me, TestPushV * MathF.Cos(r), TestPushV * MathF.Sin(r));
    }

    /// <summary>The row's stop fields.</summary>
    Dictionary<string, object?> StopRow(Spot s)
    {
        var row = _first.Row();
        row["limit"] = Limit(s);
        return row.Concat(BurstRow()).Concat(NearRow()).Concat(CheckRow()).ToDictionary(x => x.Key, x => x.Value);  // PeekReplay.Burst.cs
    }

    /// <summary>The flash's first line for a win on the move.</summary>
    string MovingText() => _first.Class == "release" ? $"WON, let go {_first.StopS * 1000:0} ms before the shot: stop first"  // idea 1797685314-0: a late release, same line
        : $"WON, moving shot ({_first.Why()}): not counted\nStop first";

    /// <summary>The flash's second line: his first shot's speed and stop (a close pistol spot: every shot's, Burst.cs).</summary>
    string StopText() => _stuck ? "" : BurstText() is { } b ? b : _first.Speed is not { } v || _nearShown ? "" : $"\nfirst shot at {v:0} u/s: " + _first.Class switch
    {
        "moving" => "MOVING", "counter" => "counter-strafed", "release" => "released (sliding stop)", _ => "standing still",
    } + TriggerTail();  // PeekReplay.Trigger.cs
}
