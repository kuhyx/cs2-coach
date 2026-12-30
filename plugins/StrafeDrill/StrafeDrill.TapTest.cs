// Self-test of a near wall in a tap-and-click rep's crosshair (idea 1798650060-0, StrafeDrill.Taps.cs). The bot playing me
// strafes on as always, but its view is turned to the nearest wall around its spot (swept by TapReach along its whole
// strafe, at most TestWallDeg off, so it still strafes over the limit). In the first opening's second rep it looks there until
// a wall has held the bot back for TestWallS, looks away, and back to the wall once he shows: he must stay at his last
// good place. In the third it looks there all the rep: he comes after TapHoldS at the killer's place. coach.strafetaps
// checks both rows: tap_wait_s, tap_wall, and tap_dist never under TapMinDist.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float TestWallS = 1f;
    const int TestWallDeg = 55, TestWallStep = 5, TestDriftDeg = 10;  // a bot's own AI turns its view about this far between two ticks
    const int TestAwayRep = 1, TestStayRep = 2;  // the tap reps played before each
    float? _testWall;  // degrees from the spot's view to the wall

    /// <summary>Self-test, the rep that looks away: once he shows, it keeps turning back to the wall and does not click before
    /// the wall is in the crosshair, TestWallS at most (a stopped bot's own AI turned its view off it: tap_wall false).</summary>
    bool TestWaitWall() => TestNoTap && _tally!.TapReps == TestAwayRep && !_tapWall && !(Server.CurrentTime - _shownAt >= TestWallS);

    /// <summary>Self-test: the yaw the bot playing me looks along this tick.</summary>
    float TestView(CCSPlayerController me, Spot s, float yaw)
    {
        if (!TestNoTap || _tally!.TapReps is not (TestAwayRep or TestStayRep)) return yaw;
        var away = _tally.TapReps == TestAwayRep && _shownAt == null && Server.CurrentTime - _tapHeldAt >= TestWallS;
        return away ? yaw : yaw + (_testWall ??= TestWall(me, s, yaw));
    }

    /// <summary>The turn with the least room: the most TapReach gives along the strafe and TestDriftDeg to each side.</summary>
    float TestWall(CCSPlayerController me, Spot s, float yaw)
    {
        if (me.PlayerPawn.Value is not { } pawn || s.Me.Pos is not { Length: 3 } p) return 0f;
        var (turn, least) = (0, float.MaxValue);
        var side = yaw * MathF.PI / 180f;
        for (var deg = -TestWallDeg; deg <= TestWallDeg; deg += TestWallStep)
        {
            var most = 0f;
            for (var off = -40f; off <= 40f; off += 40f)
                for (var drift = -TestDriftDeg; drift <= TestDriftDeg; drift += TestDriftDeg)
                    most = MathF.Max(most, TapReach(pawn, new Vector(p[0] - MathF.Sin(side) * off, p[1] + MathF.Cos(side) * off, p[2] + TestLiftZ),
                        0f, (yaw + deg + drift) * MathF.PI / 180f, s.Dist));
            if (most < least) (turn, least) = (deg, most);
        }
        _d.Trace($"test: a wall leaves at most {least:0} u at {turn} degrees off its view");
        return turn;
    }
}
