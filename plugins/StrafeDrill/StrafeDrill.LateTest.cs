// Self-test of a late counter (follow-up to idea 1797772856-1): the bot playing me tapped the other key as soon as
// he showed, 0.5 to 2.8 s before its first shot (e2e 1797945793: no rep of 24 was "late"), so the e2e's LATE check
// had nothing to check. A tap TestLateLeadS before the fight was not enough either: the bot's own AI fired 1 to 2 s
// after the fight started (e2e 1797948954, tap 1203 ms) or no staged rep came at all (1797949260: the one DM seed
// rep of the A-D half was the burst rep). Now at a far spot (the killer has his knife, First.cs; no close pistol,
// peeks, burst or unseen rep; W reps too), the fight starts as usual but with bot_dont_shoot 1: the bot playing me
// is pushed along its line (velocity only, so its AI aims) for TestLateAimS, then taps the other key, slows for
// TestLateSlowS and stops dead; TestLateLeadS after the tap the hold is lifted and its aimed shot comes then:
// over CounterS, its last fast tick within HistS, so "late". At most TestLateTries reps, until one is late, not
// moving and not unfinished (its HUD then says "LATE <ms> ms"); the row's "test_late" marks them (coach.strafelate).
// Its AI fired within 0.1 s of the lift on most tries, but on some 1.8-3.5 s later or never (a STILL or blind try;
// test servers 1 and 6, 2026-12-22, 6 of 8 tries on server 6 at 17:5x, the same config and plugins as the others):
// with no shot of its own TestLateFireS after its tap, it fires one in its name (a weapon_fire event, as TestFire).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float TestLateLeadS = 0.17f;  // the hold lifted this long after the tap: late (CounterS 0.15) yet not still
    const float TestLateAimS = 0.6f, TestLateSlowS = 0.1f;  // its AI aims this long; it slows this long after the tap
    const float TestLateFireS = 0.3f;   // no shot of its own this long after its tap: one in its name (still late)
    const int TestLateTries = 4;

    bool? _testLate;  // self-test: this rep is staged late (null: not decided, its first Live tick decides)
    bool _testLated;  // ...one was late
    int _testLateTries;
    float? _testLateFight, _testLateTap;  // ...when its fight started; when the bot playing me tapped
    float _testLateDir;
    bool _testLateHeld;  // ...bot_dont_shoot is on

    void ResetTestLate() => (_testLate, _testLateFight, _testLateTap) = (null, null, null);

    /// <summary>Self-test, each Live tick (TestStrafe): null when the rep is not staged (TestStop decides), else
    /// false: a staged rep strafes on into its fight.</summary>
    bool? TestLate(Spot s)
    {
        _testLate ??= _d.Test && !_testLated && _testLateTries < TestLateTries && s.Dist >= LongDist && !s.ClosePistol
                      && !s.CounterOnly && !_testBurst && !TestUnseen && !_testTowardRep && !_tapRep && _tally!.Reps > 0;
        return _testLate == true ? false : null;
    }

    /// <summary>Engage (TestLetGo): a staged rep's fight starts with every bot holding fire.</summary>
    void TestLateEngage(float now)
    {
        if (_testLate != true) return;
        (_testLateFight, _testLateDir) = (now, MathF.Sin((now - _repStart) * MathF.PI / 0.6f) >= 0 ? 1f : -1f);
        _testLateHeld = true;
        Server.ExecuteCommand("bot_dont_shoot 1");
    }

    /// <summary>Self-test, each fight tick of a staged rep: pushed along its line, then the tap, the stop, and the
    /// hold lifted TestLateLeadS after the tap; it stays stopped till the rep ends, as its AI walked on after a late
    /// first shot and a later shot on the move failed the rep (e2e 1797953064, 1797953383: tap 188 ms, 126 u/s).</summary>
    void TestLateFight(CCSPlayerController me, Spot s, float now)
    {
        if (_testLateFight is not { } f || _speed != null && _testLateTap == null || s.Me.Ang is not { Length: 2 } a) return;
        if (_testLateTap == null && now - f >= TestLateAimS) (_testLateTap, _testKeys) = (now, WayKey(-_side));
        var tap = _testLateTap;
        if (now - tap >= TestTapS) _testKeys = 0;
        else if (tap == null) _testKeys = WayKey(_testLateDir > 0 ? 1 : -1);
        if (now - tap >= TestLateLeadS) TestLateLift();
        if (now - tap >= TestLateFireS) TestLateFire(me, s);
        var v = now - tap >= TestLateSlowS ? 0f : StrafeSpeed * _testLateDir;
        var yaw = a[1] * MathF.PI / 180f;
        var (ux, uy) = _fwd ? (MathF.Cos(yaw), MathF.Sin(yaw)) : (-MathF.Sin(yaw), MathF.Cos(yaw));
        Game.Push(me, ux * v, uy * v);
    }

    /// <summary>The staged rep's shot, once, in its name when its AI has not fired by TestLateFireS after its tap.</summary>
    void TestLateFire(CCSPlayerController me, Spot s)
    {
        if (_speed != null || _testFiredRep == _repStart) return;
        _testFiredRep = _repStart;  // StrafeDrill.TestBlock.cs: a shot in its name this rep
        _d.Trace($"late test: no shot of its own {TestLateFireS:0.0} s after its tap, the bot playing me fires one");
        var e = new EventWeaponFire(true) { Weapon = s.Me.Weapon };
        e.Userid = me;
        e.FireEvent(false);
    }

    void TestLateLift()
    {
        if (!_testLateHeld) return;
        _testLateHeld = false;
        Server.ExecuteCommand("bot_dont_shoot 0");
        _d.Trace("late test: fire held off till now");
    }

    /// <summary>The row's "test_late" (self-test only); a staged rep counts as a try, its hold lifted.</summary>
    IEnumerable<KeyValuePair<string, object?>> TestLateRow(string result)
    {
        if (!_d.Test) return [];
        TestLateLift();
        if (_testLate == true)
        {
            _testLateTries++;
            _testLated |= _stop == "late" && result is not ("moving" or "unfinished");
        }
        return new Dictionary<string, object?> { ["test_late"] = _testLate == true };
    }
}
