// StrafeDrill: a rep he is away from (review 1797518682-3). The Esc menu and the scoreboard at
// t=255 made a rep a 21.9 s unseen timeout that trained nothing, raised the spot's weight and
// ate the session's minutes. The server can't see a menu, only what he sends: before the bot
// shows, no key held and his view still for IdleS (the Esc menu, alt-tab, away), or the
// scoreboard held (its button, IN_SCORE), pauses the rep: no row, no weight, the session's
// clock stopped. His next key or turn starts the same spot again, and the clock gets that time
// back (from his last input). The rep's row then tells "away" (why, each time) and "away_s".
// Only here, not in DrillCore: in the hold-an-angle drills (peeks, crosshair) a still view
// with no key is the drill itself, and each drill knows when its reps wait for him.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float IdleS = 3f;        // no input this long before he shows: the rep pauses
    const float TurnDeg = 0.01f;   // his view turned more than this in a tick: input
    const float TestAwayS = 1f;    // self-test: the bot playing me is away this long
    const float TestBoardS = 0.5f; // ...and holds the scoreboard this far into the rep (he can't show yet)

    float _inputAt, _pitch, _yaw;  // his last input (server time); his view at the last tick
    float _awayFrom, _awayAt;      // paused: his last input before it; when it paused
    string _awayWhy = "";          // idle or scoreboard
    double _awayLeft;              // the session's seconds left, as the clock stopped
    readonly List<string> _aways = new();  // this rep's pauses, for its row
    double _awayS;
    int _testAway;                 // self-test: 0 idle next, 1 the scoreboard next, 2 done

    void ResetAway(float now) => _inputAt = now;

    /// <summary>Wait: true if he is away now (the rep paused). Keys other than the scoreboard,
    /// or a turn of his view, are input.</summary>
    bool Away(CCSPlayerController me, float now)
    {
        var (input, board) = Input(me);
        if (input) _inputAt = now;
        if (!board && now - _inputAt < IdleS) return false;
        _phase = Phase.Away;
        _awayAt = now;
        _awayWhy = board ? "scoreboard" : "idle";
        _awayFrom = board ? now : _inputAt;
        _awayLeft = _d.SecondsLeft() + (now - _awayFrom);
        Server.ExecuteCommand("bot_stop 1");
        _d.Trace($"away ({_awayWhy}, last input {now - _inputAt:0.0}s ago): the rep and the clock wait");
        _d.Console($"paused ({_awayWhy}): {DrillKit.Clock(_awayLeft)} left, the clock waits");  // the HUD: AwayHud alone
        return true;
    }

    /// <summary>Away, every tick: the bot stays hidden; his first input (scoreboard closed) brings the rep back.</summary>
    void Paused(float now)
    {
        if (_d.Me() is not { } me) return;
        if (_d.Bot() is { } bot) Hide(bot);
        if (_d.Test && now - _awayAt >= TestAwayS) _testKeys = PlayerButtons.Moveleft;  // back
        var (input, board) = Input(me);
        if (!input || board) return;
        Back(now);
        Later(0.2f);
    }

    /// <summary>Back (or F6/F7 while away): the clock gets the time since his last input back.</summary>
    void Back(float now)
    {
        var gone = now - _awayFrom;
        _aways.Add(_awayWhy);
        _awayS += gone;
        if (_d.Started is { } t0) _d.Started = t0 + gone;
        if (_d.Test) _testAway++;
        _d.Trace($"back after {gone:0.0}s ({_awayWhy}): the same spot again, the clock goes on");
        _phase = Phase.Pause;
    }

    /// <summary>The row's away fields, then cleared for the next rep.</summary>
    (List<string>?, double?) Aways()
    {
        var r = _aways.Count > 0 ? (new List<string>(_aways), Math.Round(_awayS, 1)) : ((List<string>?)null, (double?)null);
        _aways.Clear();
        _awayS = 0;
        return r;
    }

    string AwayHud() => $"PAUSED: {(_fwd ? "walk W" : "strafe A-D")} to go on";  // one sentence; the time left is on his console

    /// <summary>Input: a key held (not the scoreboard) or his view turned; board: the scoreboard
    /// held. His buttons, or in the self-test the bot playing me's.</summary>
    (bool Input, bool Board) Input(CCSPlayerController me)
    {
        var keys = _d.Test ? _testKeys
            : me.Pawn.Value?.MovementServices is { } m ? (PlayerButtons)m.Buttons.ButtonStates[0] : 0;
        var turned = !_d.Test && Turned(me);  // every tick: the view to compare with next time (a bot's view is its AI's)
        return ((keys & ~PlayerButtons.Scoreboard) != 0 || turned, (keys & PlayerButtons.Scoreboard) != 0);
    }

    /// <summary>His view moved since the last call.</summary>
    bool Turned(CCSPlayerController me)
    {
        if (me.PlayerPawn.Value is not { } pawn) return false;
        var (p, y) = (pawn.EyeAngles.X, pawn.EyeAngles.Y);
        var turned = MathF.Abs(p - _pitch) > TurnDeg || MathF.Abs(y - _yaw) > TurnDeg;
        (_pitch, _yaw) = (p, y);
        return turned;
    }

    /// <summary>Self-test, Wait: the first rep the bot playing me stands idle (no key, still)
    /// until it pauses; back, it strafes with the scoreboard held, so the rep pauses again.</summary>
    void TestWait(CCSPlayerController me, Spot s, float t)
    {
        if (_testAway == 0 && _tally!.Reps > 0) _testAway = 2;  // a hot reload: done before it
        if (_testAway == 0)
        {
            _testKeys = 0;
            return;
        }
        TestStrafe(me, s, t);
        TestEarly(me, s);  // StrafeDrill.Shown.cs
        if (_testAway == 1 && t > TestBoardS) _testKeys |= PlayerButtons.Scoreboard;
    }
}
