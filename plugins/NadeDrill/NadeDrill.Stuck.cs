// NadeDrill: being stuck is seen, not asked for (kuhy 2026-12-18: "if I am stuck should be
// figured out by the map and fixed on its own"). A miss gives the next try one step more help
// (Tally.Level, StartRep); so does trying with no throw for Session.Stuck (45 s from spawn, 30 s
// on the spot): a "stuck" row, a missed throw (a call you cannot find counts as missed). With
// the marks and exact angles already shown there is no more to give: back on the spot on the
// exact angles, the clock again.
// The clocks run only while he plays (review 1797593309: spot 1's counted throw went 116 s with
// the Esc menu and scoreboard open and was logged "stuck"). The server can't see a menu, only
// what he sends: no key and no turn of his view for IdleS (the Esc menu, alt-tab, away), or the
// scoreboard held (IN_SCORE), pauses the throw: its stuck clock and its "secs" wait, the HUD
// says PAUSED. Back after RestartS or more, the throw starts again (no row; still the counted
// one); back sooner (a still aim held before the release) he goes on where he stands. The next
// row's "paused_s" tells the paused seconds (from his last input); the session's idle: Idle.cs.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace NadeDrill;

public sealed partial class NadeDrill
{
    const float IdleS = 3f;        // no input this long: he is away, the throw pauses
    const float TurnDeg = 0.01f;   // his view turned more than this in a tick: input
    const float RealRestartS = 10f, TestRestartS = 4f;   // paused this long (a menu, alt-tab): back, the throw starts again
    float RestartS => _d.Test ? TestRestartS : RealRestartS;   // self-test: its idle rep idles past it (TestKeys)
    const float TestBoardS = 0.5f; // self-test: the bot playing me holds the scoreboard this long on the first throw

    float _stuckFrom, _inputAt, _pitch, _yaw, _testFrom;
    float? _awayFrom;              // paused: his last input before it
    string _awayWhy = "";          // idle or scoreboard
    double _pausedS;               // paused seconds since the last row
    bool _testIdled;               // self-test: the idle pause of the second throw is done

    /// <summary>A throw begins (or he is put back): the stuck clock from now; a pause ends.</summary>
    void StuckStart(float now)
    {
        Unpause(now);
        _stuckFrom = _inputAt = _testFrom = now;
    }

    /// <summary>Each tick while he may throw: true if he was stuck (the throw is over or he was put
    /// back) or the throw is paused.</summary>
    bool StuckNow()
    {
        if (_d.Session is not { } session) return false;
        var now = Server.CurrentTime;
        var (input, board) = _d.Me() is { } me ? Input(me, now) : (false, false);
        if (input) _inputAt = now;
        if (_awayFrom != null)
        {
            if (input && !board) Back(now);
            return true;
        }
        if (board || now - _inputAt >= IdleS)
        {
            _awayFrom = board ? now : _inputAt;
            _awayWhy = board ? "scoreboard" : "idle";
            _d.Trace($"paused ({_awayWhy}, last input {now - _inputAt:0.0}s ago): the throw's clock waits");
            return true;
        }
        var secs = session.Stuck(_view);
        if (now - _stuckFrom < secs || Refinding) return false;   // Refind.cs: no time limit
        Stuck(secs);
        return _phase != Phase.Ready;
    }

    /// <summary>His first input after a pause: a long one starts the throw again, a short one goes on.</summary>
    void Back(float now)
    {
        var gone = Unpause(now);
        if (_d.Test && _tally!.Throws == 1) _testIdled = true;
        if (gone < RestartS) return;
        _d.Flash("Back: this throw again", 2f);
        _phase = Phase.Pause;
        Later(0.2f);
    }

    /// <summary>A pause ends: the throw's clocks get its time back; its seconds go on the next row.</summary>
    float Unpause(float now)
    {
        if (_awayFrom is not { } from) return 0f;
        var gone = now - from;
        _awayFrom = null;
        _stuckFrom += gone;
        _repStart += gone;
        _pausedS += gone;
        if (_awayWhy == "idle" && _tally != null) _tally.IdleS += gone;   // the session's (Idle.cs)
        _d.Trace($"back after {gone:0.0}s ({_awayWhy}): " + (gone >= RestartS ? "the throw again" : "on, the clock goes on"));
        return gone;
    }

    /// <summary>The row's "paused_s" (null: none), then cleared.</summary>
    double? PausedS()
    {
        var s = _pausedS > 0 ? Math.Round(_pausedS, 1) : (double?)null;
        _pausedS = 0;
        return s;
    }

    /// <summary>Input: a key held (not the scoreboard) or his view turned; board: the scoreboard
    /// held. His buttons, or in the self-test the bot playing me's (TestKeys).</summary>
    (bool Input, bool Board) Input(CCSPlayerController me, float now)
    {
        if (_d.Test)
        {
            var k = TestKeys(now);
            return ((k & ~PlayerButtons.Scoreboard) != 0, (k & PlayerButtons.Scoreboard) != 0);
        }
        if (me.PlayerPawn.Value is not { } pawn) return (false, false);
        var keys = pawn.MovementServices is { } m ? (PlayerButtons)m.Buttons.ButtonStates[0] : 0;
        var (p, y) = (pawn.EyeAngles.X, pawn.EyeAngles.Y);
        var turned = MathF.Abs(p - _pitch) > TurnDeg || MathF.Abs(y - _yaw) > TurnDeg;
        (_pitch, _yaw) = (p, y);
        return ((keys & ~PlayerButtons.Scoreboard) != 0 || turned, (keys & PlayerButtons.Scoreboard) != 0);
    }

    /// <summary>Self-test, by the throws so far (the e2e's hot reload comes after the first): on
    /// the first the bot playing me holds the scoreboard for TestBoardS (a short pause: it goes
    /// on); on the second it is idle past RestartS (no test throw, TestIdle) and comes back: that
    /// throw starts again. Else always input.</summary>
    PlayerButtons TestKeys(float now)
    {
        var t = now - _testFrom;
        return _tally!.Throws switch
        {
            0 when t < TestBoardS => PlayerButtons.Scoreboard,
            1 when TestIdle && t < RestartS + 0.5f => 0,
            _ => PlayerButtons.Forward,
        };
    }

    bool TestIdle => _d.Test && _tally!.Throws == 1 && !_testIdled;

    /// <summary>No throw in `secs`: with more help to give, a missed throw ("stuck"), the next try
    /// gets it; with the marks already shown, back on the spot on the exact angles.</summary>
    void Stuck(float secs)
    {
        if (Current is not { } s) return;
        StuckStart(Server.CurrentTime);
        if (_view is "learn" or "hints")
        {
            if (_d.Me() is { } me && s.Pos != null)
            {
                Game.Place(me, s.Start(exact: true));
                Settle(me);   // Held.cs
                _placed = s.Ang;   // his mouse's drift from here (Drift.cs)
            }
            _d.Flash("Back on the spot, on the exact angles: crosshair on the yellow cross", 3f);
            return;
        }
        _thrownAt = Server.CurrentTime;
        _releaseT = null;
        _why = $"no throw in {secs:0} s";
        EndThrow(null, "stuck");
    }
}
