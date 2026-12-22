// XhairReplay: a rep he is away from is paused, not lost (idea 1797606364-0; review 1797606364: in session
// de_dust2 his input log shows no mouse or button input for up to 100 s across reps 228-239, only letter keys;
// the 10 timeout_unseen reps of about 7.5 s on spots he had played normally counted as lost and weighed those
// spots up). The idle pause of the strafe, peek and trade drills (StrafeDrill.Away.cs, TradeDrill.Afk.cs), ported.
// The server can't see a menu, only what he sends: in Hold before his first sight of the bot, no key held and his
// view still for AfkS since his last input or the rep's clock (the draw before it is no idle), or the scoreboard
// held (IN_SCORE) in Hold, pauses the rep (Phase.Afk): the bot stays still, his weapons are held (RepOver), and
// one row without a "result" ({"event": "away", why: idle|scoreboard, spot, label, idle_s}: the score, the weights
// and the tally ignore it, as the session's end row). The HUD's spot line says "PAUSED (no input)..." (it replaces
// that line, no line is added). His next input (the scoreboard closed), or F6/F7, ends it: the session's clock gets
// the time since his last input back (DrillCore Started; the coach's count of his active minutes needs none), the
// same spot starts again, and its row logs "afk_s". Self-test: the rep after its first counted one, once the
// e2e's hot reload is done, has the bot playing him idle (it gives no input anyway; it is seen at once, so here the
// pause comes TestIdleS into Hold), and it is back TestAwayS later. The reload comes 0.6 s of real time after the
// first rep, at 4 times the speed right in this pause: the new build staged it again (two away rows, 2026-12-23).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace XhairReplay;

public sealed partial class XhairReplay
{
    const float AfkS = 2f;         // no input this long in Hold, before first sight: he is away
    const float TurnDeg = 0.01f;   // his view turned more than this in a tick: input
    const float TestIdleS = 0.05f; // self-test: the staged rep pauses this far into Hold
    const float TestAwayS = 1f;    // ... and comes back this long after the pause

    float _lastInput, _awayFrom, _awayAt, _pitch, _yaw;  // his last input; paused: his last input before it, when it paused
    double _awayLeft, _afkS;       // the session's seconds left as it paused; away before the next row
    int _idleKept;                 // the paused rep's idle clicks (its pause before it): the next row's, with its own
    string _awayWhy = "";
    bool _away;
    int _testAfk;                  // self-test: 0 not yet, 1 the rep is away, 2 done
    bool _reloaded;                // this build took the session over from the one before it (a hot reload)

    /// <summary>Every tick: true while he is away (the rep paused), and the tick does nothing else.</summary>
    bool Away()
    {
        var me = _d.Me();
        if (me == null || _tally == null) return _phase == Phase.Afk;
        var now = Server.CurrentTime;
        var (input, board) = Input(me);
        if (input) _lastInput = now;
        if (_phase == Phase.Afk)
        {
            _safety.Hold(me);  // his weapons stay held
            if (_d.Test && now - _awayAt >= TestAwayS) (input, board, _testAfk) = (true, false, 2);
            if (input && !board) Back(now, resume: true);
            return true;
        }
        if (_away) Back(now, resume: false);  // F6/F7 left the pause
        if (_phase != Phase.Hold) return false;
        if (_d.Test && _testAfk == 0 && _reloaded && _tally.Reps >= 1) _testAfk = 1;
        var from = MathF.Max(_lastInput, _repStart);  // the rep's clock: the draw before it is no idle
        var idle = _d.Test ? _testAfk == 1 && now - _repStart >= TestIdleS : _seenAt == null && now - from >= AfkS;
        if (!board && !idle) return false;
        Pause(now, board ? now : from, board ? "scoreboard" : "idle");
        return true;
    }

    /// <summary>Input: a key held (not the scoreboard) or his view turned; board: the scoreboard held. His buttons
    /// (the self-test's bot playing him has none).</summary>
    (bool Input, bool Board) Input(CCSPlayerController me)
    {
        if (_d.Test) return (false, false);
        var keys = me.PlayerPawn.Value?.MovementServices is { } m ? (PlayerButtons)m.Buttons.ButtonStates[0] : 0;
        var turned = false;
        if (me.PlayerPawn.Value is { } pawn)
        {
            var (p, y) = (pawn.EyeAngles.X, pawn.EyeAngles.Y);
            turned = MathF.Abs(p - _pitch) > TurnDeg || MathF.Abs(y - _yaw) > TurnDeg;
            (_pitch, _yaw) = (p, y);
        }
        return ((keys & ~PlayerButtons.Scoreboard) != 0 || turned, (keys & PlayerButtons.Scoreboard) != 0);
    }

    /// <summary>The rep pauses: one event row, no result; the bot and his weapons held.</summary>
    void Pause(float now, float from, string why)
    {
        if (Current is not { } s || _tally == null) return;
        (_phase, _away, _awayAt, _awayFrom, _awayWhy) = (Phase.Afk, true, now, from, why);
        _awayLeft = _d.SecondsLeft();
        _idleKept += _idleRow.TryGetValue("idle", out var i) && i is int n ? n : 0;
        RepOver();  // XhairReplay.Safety.cs
        HideHint();
        _d.Trace($"away ({why}, last input {now - from:0.0}s ago): the rep and the clock wait");
        _d.Row(new Dictionary<string, object?>
        {
            ["event"] = "away", ["why"] = why, ["spot"] = _tally.Current + 1, ["label"] = s.Label, ["idle_s"] = Math.Round(now - from, 2),
        });
    }

    /// <summary>Back (his input, or F6/F7): the clock gets the time since his last input back; on his input the same
    /// spot starts again.</summary>
    void Back(float now, bool resume)
    {
        var gone = now - _awayFrom;
        _away = false;
        _afkS += gone;
        if (!_d.Test && _d.Started is { } t0) _d.Started = t0 + gone;  // a self-test's clock is game time (Played.cs)
        _d.Trace($"back after {gone:0.0}s ({_awayWhy}): the same spot again, the clock goes on");
        if (resume) Restart(skip: false);
    }

    /// <summary>The HUD while paused: it replaces the spot and result sentences.</summary>
    string AwayHud() => _awayWhy == "idle" ? "PAUSED (no input): move or click to go on" : "PAUSED (scoreboard): close it to go on";

    /// <summary>The next row's afk_s (null: no pause before it) and the paused rep's idle clicks, then cleared.</summary>
    Dictionary<string, object?> AwayRow()
    {
        var r = new Dictionary<string, object?> { ["afk_s"] = _afkS > 0 ? Math.Round(_afkS, 1) : null };
        if (_idleKept > 0) r["idle"] = (_idleRow.TryGetValue("idle", out var i) && i is int n ? n : 0) + _idleKept;
        (_afkS, _idleKept) = (0, 0);
        return r;
    }
}
