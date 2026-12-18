// NadeDrill: being stuck is seen, not asked for (kuhy 2026-12-18: "if I am stuck should be
// figured out by the map and fixed on its own"). A miss gives the next try one step more help
// (Tally.Level, StartRep); so does trying with no throw for Session.Stuck (45 s from spawn, 30 s
// on the spot): a "stuck" row, a missed throw (a call you cannot find counts as missed). With
// the marks and exact angles already shown there is no more to give: back on the spot on the
// exact angles, the clock again. The clock runs only while he plays: no key and no turn of his
// view for IdleS (a menu, the scoreboard, alt-tab) and it waits.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace NadeDrill;

public sealed partial class NadeDrill
{
    const float IdleS = 3f;        // no input this long: he is away, the stuck clock waits
    const float TurnDeg = 0.01f;   // his view turned more than this in a tick: input

    float _stuckFrom, _stuckTick, _inputAt, _pitch, _yaw;

    /// <summary>A throw begins: the stuck clock from now.</summary>
    void StuckStart(float now) => _stuckFrom = _stuckTick = _inputAt = now;

    /// <summary>Each tick while he may throw: true if he was stuck (the throw is over or he was put back).</summary>
    bool StuckNow()
    {
        if (_d.Session is not { } session) return false;
        var now = Server.CurrentTime;
        if (!_d.Test && _d.Me() is { } me && Input(me)) _inputAt = now;
        if (!_d.Test && now - _inputAt >= IdleS) _stuckFrom += now - _stuckTick;   // away: the clock waits
        _stuckTick = now;
        var secs = session.Stuck(_view);
        if (now - _stuckFrom < secs) return false;
        Stuck(secs);
        return _phase != Phase.Ready;
    }

    bool Input(CCSPlayerController me)
    {
        if (me.PlayerPawn.Value is not { } pawn) return false;
        var keys = pawn.MovementServices is { } m ? (PlayerButtons)m.Buttons.ButtonStates[0] : 0;
        var (p, y) = (pawn.EyeAngles.X, pawn.EyeAngles.Y);
        var turned = MathF.Abs(p - _pitch) > TurnDeg || MathF.Abs(y - _yaw) > TurnDeg;
        (_pitch, _yaw) = (p, y);
        return (keys & ~PlayerButtons.Scoreboard) != 0 || turned;
    }

    /// <summary>No throw in `secs`: with more help to give, a missed throw ("stuck"), the next try
    /// gets it; with the marks already shown, back on the spot on the exact angles.</summary>
    void Stuck(float secs)
    {
        if (Current is not { } s) return;
        StuckStart(Server.CurrentTime);
        if (_view is "learn" or "hints")
        {
            if (_d.Me() is { } me && s.Pos != null) Game.Place(me, s.Start(exact: true));
            _d.Flash("Back on the spot, on the exact angles: crosshair on the yellow cross", 3f);
            return;
        }
        _thrownAt = Server.CurrentTime;
        _releaseT = null;
        _why = $"no throw in {secs:0} s";
        EndThrow(null, "stuck");
    }
}
