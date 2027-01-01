// Self-test: the bot playing him looks at the killer (e2e 2026-12-18: whole sessions came out all
// missed_unseen or all lost). The self-test's killer stands 150 u ahead of him, his back to him
// (coach.tradedrill.in_view), so a rep is fought only when the bot spots him first. But a bot's eyes come
// from its own look (CCSBot m_lookYaw, m_lookPitch), which it writes to them every tick, bot_stop or
// not: the view StartRep's Game.Place gives it was gone the next tick (UtilityDrill.Bots.cs found the
// same), and the bot kept one look for a whole session (a failing run: 99.7-104.3 degrees off the
// killer at the cue on all 84 reps). Looking away, it never saw him (missed_unseen), or he turned and
// killed it (lost). So each Wait and Live tick, until the bots fight and it has spotted him, its look
// and eyes are set from its origin to his (both stand), in Wait to where he will stand. Not in the Live
// of a staged miss (TradeDrill.Test.cs). Until the line opens, on a spot with no "Look left" yet, its view is
// TestOffDeg right of him, as his was at Bombsite A: the spot's 2nd such rep brings the sentence, and once told it
// looks at him, which drops it (Model.Aim.cs); not in the Live of the looked-away rep, which stays TestAwayDeg off.
// The live drill: he is no bot, nothing here runs.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float TestAwayDeg = 90f;  // the looked-away rep: turned this far left of him, so he is RIGHT 90
    const float TestOffDeg = 35f;
    float? _testAimCue;          // the cue whose aim was traced

    /// <summary>Wait and Live, each tick (SampleStop): the self-test's bot playing him looks at the killer.</summary>
    void TestAim(Spot s)
    {
        if (!_d.Test || _testMiss || _d.Me() is not { } me || me.PlayerPawn.Value is not { AbsOrigin: { } o } pawn) return;
        var killer = Killer();
        var live = _phase == Phase.Live;
        if (live && _fight && !_testAway && killer != null && Game.Spotted(killer, me)) return;  // the bots fight: its own aim
        var k = live && killer?.PlayerPawn.Value?.AbsOrigin is { } ko ? new[] { ko.X, ko.Y, ko.Z } : s.Killer.Pos;
        if (k is not { Length: 3 }) return;
        var (dx, dy, dz) = (k[0] - o.X, k[1] - o.Y, k[2] - o.Z);
        var yaw = MathF.Atan2(dy, dx) * 180f / MathF.PI + (live && _testAway ? TestAwayDeg : 0f);
        var pitch = -MathF.Atan2(dz, MathF.Sqrt(dx * dx + dy * dy)) * 180f / MathF.PI;
        if (live && _cueT != _testAimCue)
        {
            _testAimCue = _cueT;
            _d.Trace($"self-test aim at the cue: eyes {MathF.Abs(AimOff(pawn.EyeAngles.Y, yaw)):0.0} deg off the killer");
        }
        if (_sawPos == null && !(live && _testAway) && _progress is { Looking: false }) yaw -= TestOffDeg;
        if (pawn.Bot is { } bot)
        {
            bot.LookYaw = bot.LookAheadAngle = bot.ForwardAngle = yaw;
            bot.LookPitch = bot.LookUpAngle = pitch;
            bot.LookYawVel = bot.LookPitchVel = 0f;
        }
        if (MathF.Abs(AimOff(pawn.EyeAngles.Y, yaw)) + MathF.Abs(pawn.EyeAngles.X - pitch) < 0.5f) return;
        pawn.EyeAngles.X = pitch;
        pawn.EyeAngles.Y = yaw;
        Utilities.SetStateChanged(pawn, "CCSPlayerPawn", "m_angEyeAngles");
    }

    /// <summary>a - b in degrees, in -180..180.</summary>
    static float AimOff(float a, float b) => ((a - b) % 360f + 540f) % 360f - 180f;
}
