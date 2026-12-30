// StrafeDrill's bots: where the killer waits, how he comes in along his path from the demo,
// and the self-test's bot playing me.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    /// <summary>The bot waits out of sight, far below the spot (no death, no kill feed). Freeze
    /// alone does not hold a bot there: he fell to the world's floor and died after 5.7 s, so a
    /// rep that waited for a strafe that long restarted forever (live, 2026-12-15). OnTick
    /// puts him back every tick while he waits.</summary>
    void Hide(CCSPlayerController bot)
    {
        if (Current?.Killer.Pos is not { Length: 3 } p) return;
        Game.Move(bot, new Pose(p[0], p[1], p[2] - 4000f, 0, 0, 0, 0, 0));
        Game.Freeze(bot, true);
    }

    /// <summary>He comes in somewhere on the first 30 % of the killer's path (where the killer
    /// was seconds before contact, out of the action), so the timing can't be learned; or where
    /// he stood if the demo has no path.</summary>
    void Show(CCSPlayerController bot, Spot s)
    {
        Game.Freeze(bot, false);
        Arm(bot, s);  // the killer's gun (self-test, a long spot: his knife, StrafeDrill.First.cs)
        TestTough(bot, s);  // self-test: a FINISH rep's killer outlives the first hit (StrafeDrill.TestBlock.cs)
        _walkOff = WalkOff(s, _rng.NextDouble());  // StrafeDrill.TestSpeed.cs
        if (s.Walk > 0) Game.Move(bot, Path16.At(s.KillerFrames, _walkOff));
        else Game.Place(bot, s.Killer);
        _arrived = s.Walk <= 0;
        _shownAt = Server.CurrentTime;
        _phase = Phase.Live;
        TowardShow(bot, s);  // off the crosshair toward his strafe (StrafeDrill.Toward.cs)
        TapShow(bot);  // a tap rep: knife only, frozen on his crosshair line (StrafeDrill.Taps.cs)
        _d.Trace($"he comes in after {_shownAt - _repStart:0.0}s, {s.Walk - _walkOff:0.0}s of a {s.Walk:0.0}s walk");
    }

    /// <summary>Every tick until he arrives (or the fight starts): the killer's path, as in the match.</summary>
    void WalkIn(CCSPlayerController bot, Spot s, float now)
    {
        if (_arrived || _shownAt is not { } shown) return;
        var t = now - shown + _walkOff;
        if (t < s.Walk)
        {
            Game.Move(bot, Path16.At(s.KillerFrames, t));
            return;
        }
        _arrived = true;
        Game.Place(bot, s.Killer);
    }

    PlayerButtons _testKeys;  // self-test: the A/D keys the bot playing me holds (it is moved, not keyed)
    float? _testStopAt;
    const float TestTapS = 0.08f;
    const float TestLiftZ = 2f;  // over his recorded z (0.1 u): at Bombsite B vs Hole (z 119.0) it sank into the floor, stuck, speed 0

    /// <summary>Self-test: the bot playing me strafes left-right across the line to him, holding A
    /// or D; once he shows, it stops dead first with a tap of the other key (a counter-strafe) at
    /// every other spot, taking turns each lap (each spot once), so both outcomes show (a close
    /// pistol spot: once the streak breaks; a W rep: forward and back, always the S tap); at the fight it lets go. It floats TestLiftZ over the spot: he only comes while it strafes.</summary>
    void TestStrafe(CCSPlayerController me, Spot s, float t)
    {
        if (s.Me.Pos is not { Length: 3 } p || s.Me.Ang is not { Length: 2 } a) return;
        var lap = _tally!.Reps / Math.Max(1, _d.Session?.Spots.Count ?? 1);
        var stop = _phase == Phase.Live && (TestLate(s) ?? TestStop(s, lap));  // a close pistol spot: StrafeDrill.Streak.cs; a late one: LateTest.cs
        var yaw = a[1] * MathF.PI / 180f;
        var dir = MathF.Sin(t * MathF.PI / 0.6f) >= 0 ? 1f : -1f;   // flip every 0.6 s
        var v = stop ? 0f : StrafeSpeed * dir;
        if (stop)
        {
            _testStopAt ??= t;
            _testKeys = t - _testStopAt < TestHoldS && !TestNoTap ? WayKey(-_side) : 0;  // no tap: Taps.cs
            if (Game.Speed(me) < 1f && !TestWaitWall()) return;  // TapTest.cs
        }
        else _testKeys = WayKey(dir > 0 ? 1 : -1);  // +dir: to his left (a W rep: forward)
        var off = 40f * MathF.Sin(t * MathF.PI / 0.6f);
        var (ux, uy) = _fwd ? (MathF.Cos(yaw), MathF.Sin(yaw)) : (-MathF.Sin(yaw), MathF.Cos(yaw));
        Game.Move(me, new Pose(p[0] + ux * off, p[1] + uy * off, p[2] + TestLiftZ, TestView(me, s, a[1]), a[0], ux * v, uy * v, 0));
    }
}
