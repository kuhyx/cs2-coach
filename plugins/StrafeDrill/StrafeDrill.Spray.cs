// StrafeDrill ends a long-range held spray (review 1797862536: spot 23, Long A vs Extended A at 916 u, took a
// full 20-round M4A1-S magazine for 0 damage and ran 11.8 s, no new strafe in it; the xhair and peeks drills
// already end such reps, ideas 1797606364-4, 1797771641-4 and 1797596495-0). At a spot LongDist or more with any
// gun but the AWP or the Scout, a run of shots each less than SprayGapS after the one before with no new counter
// tap between them (Sample's _taps) ends the rep "sprayed" at its SprayShots-th shot while the bot is still alive
// (checked the next frame, so a 5th shot that kills is a kill): bad, +2 weight like a loss, never won or clean.
// A shot on the move still ends the rep MOVING first. HUD: the result's one sentence is "SPRAYED 5" (one word +
// one number, it replaces the result, no new line); the row logs "spray_run" (the longest such run), "spray_rule"
// (the rule held at this spot and gun) (coach.strafespray).
// Self-test: at a long spot whose rep is no burst or follow-up rep, the bot has TestSprayHp (Arm), so the bot
// playing me (his knife at a long spot keeps it coming) keeps firing until a rep ends sprayed ("test_spray" on
// its row; at most TestSprayTries reps). It taps at range, so once its own first held shot is in, the run goes on
// in its name (TestSprayFire). Its other reps keep their wins: the rule ends the staged reps only.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const int SprayShots = 5;       // the shot of a held run that ends the rep
    const float SprayGapS = 0.25f;  // shots closer than this are one held run
    const int TestSprayHp = 5000, TestSprayTries = 4;
    const float TestSprayGapS = 0.1f;  // self-test: its run's next shot, under SprayGapS
    static readonly HashSet<string> Bolt = new() { "weapon_awp", "weapon_ssg08" };  // a bolt-action shot is no spray

    int _sprayRun, _sprayMax, _sprayTaps;
    float? _sprayLast;
    bool _testSpray, _testSprayed;  // self-test: this rep is staged to spray; one ended sprayed
    int _testSprayTries;

    /// <summary>The rule holds at this spot with its gun.</summary>
    static bool SprayRule(Spot s) => s.Dist >= LongDist && !Bolt.Contains(s.Me.Weapon);

    /// <summary>StartRep, after ResetFollow.</summary>
    void ResetSpray(Spot s)
    {
        _sprayRun = _sprayMax = 0;
        _sprayTaps = _taps;
        _sprayLast = null;
        _testSpray = _d.Test && !_testSprayed && _testSprayTries < TestSprayTries && SprayRule(s) && !_testBurst && !_testFollow
                     && (_testLated || _testLateTries >= TestLateTries);  // a W rep too; after the late test (LateTest.cs), never on its reps
    }

    /// <summary>Arm, self-test: the staged rep's bot can't die before the run is long.</summary>
    void TestSprayArm(CCSPlayerController bot)
    {
        if (!_testSpray || bot.PlayerPawn.Value is not { } pawn) return;
        pawn.Health = TestSprayHp;
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
    }

    /// <summary>His shot (OnFire, not on the move): the run grows; its SprayShots-th ends the rep next frame, the bot alive.</summary>
    void SprayShot(Spot s, float now)
    {
        _sprayRun = _sprayLast is { } l && now - l < SprayGapS && _taps == _sprayTaps ? _sprayRun + 1 : 1;
        (_sprayLast, _sprayTaps, _sprayMax) = (now, _taps, Math.Max(_sprayMax, _sprayRun));
        if (!SprayRule(s) || _sprayRun != SprayShots || (_d.Test && !_testSpray)) return;  // self-test: the staged reps only
        var rep = _repStart;
        Server.NextFrame(() =>
        {
            if (_repStart != rep || _phase is not (Phase.Live or Phase.Fight) || _d.Bot()?.PlayerPawn.Value is not { Health: > 0 }) return;
            _d.Trace($"sprayed: {SprayShots} shots under {SprayGapS} s apart, no new tap, at {s.Dist:0} u");
            EndRep("sprayed");
        });
    }

    /// <summary>Self-test, Fight: after the bot playing me's own held shot on a staged rep, one more in its name (a
    /// weapon_fire event, as TestFire) every TestSprayGapS while it is under the limit (ResetSpray clears _sprayLast).</summary>
    void TestSprayFire(CCSPlayerController me, Spot s, float now)
    {
        if (!_testSpray || _sprayLast is not { } l || now - l < TestSprayGapS || Game.Speed(me) > s.Limit) return;
        var e = new EventWeaponFire(true) { Weapon = s.Me.Weapon };
        e.Userid = me;
        e.FireEvent(false);
    }

    string? SprayHud(string result) => result == "sprayed" ? $"SPRAYED {SprayShots}" : null;

    /// <summary>A try is a staged rep with a held shot that did not end moving (moving ends a rep before a spray can).</summary>
    IEnumerable<KeyValuePair<string, object?>> SprayRow(Spot s, string result)
    {
        if (_testSpray && _sprayMax > 0 && result != "moving") (_testSprayed, _testSprayTries) = (_testSprayed || result == "sprayed", _testSprayTries + 1);
        var row = new Dictionary<string, object?> { ["spray_run"] = _sprayMax, ["spray_rule"] = SprayRule(s) };
        if (_d.Test) row["test_spray"] = _testSpray;
        return row;
    }
}
