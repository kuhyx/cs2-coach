// Self-test of "EARLY 30 ms" (StrafeDrill.Judge.cs Result, coach/strafeearly.py). A push at a steady speed is never
// slowing, so the shots the bot playing me fired on the move all said MOVING. Once, in a close pistol fight while it
// is above the limit, it is slowed just under it and fires on that tick: the real TooSoon path, moving and early.
// A rep where its own AI fired first, or it never got above the limit, leaves it to the next one.
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    bool _testEarlied;  // self-test: a shot fired too early in its stop ended a rep

    /// <summary>Self-test, TestFire: the shot fired in its name as it stops; true if fired.</summary>
    bool TestEarly(CCSPlayerController me, Spot s, float now)
    {
        if (_testEarlied || _speed != null || _testFiredRep == _repStart || _hist.Count == 0 || _hist.Last().V <= s.Limit
            || s.Me.Ang is not { Length: 2 } a) return false;
        var yaw = a[1] * MathF.PI / 180f;
        var v = s.Limit * 0.8f;
        Game.Push(me, -MathF.Sin(yaw) * v, MathF.Cos(yaw) * v);
        _testFiredRep = _repStart;
        _d.Trace("test: the bot playing me fires right after it was above the limit: too early");
        var e = new EventWeaponFire(true) { Weapon = s.Me.Weapon };
        e.Userid = me;
        e.FireEvent(false);
        _testEarlied = _earlyMs != null;
        return true;
    }
}
