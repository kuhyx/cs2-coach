// A rep he is away from (review 1797757861: the cue frames at t 70.36, 82.11, 110.84 and 127.55 show the Esc menu
// and the scoreboard over live reps, logged lost and missed_unseen; they put spot 1 back to slow and parked it).
// The idle pause of the strafe and peek drills (StrafeDrill.Away.cs, PeekReplay.Away.cs), ported. The server can't
// see a menu, only what he sends: in Wait and Live (not the first rep's wait for him, Ready.cs), no key held and
// his view still (Ready.cs Input) for AfkS since his last input or the rep's clock (the pause before it, reading
// the result, is no idle), or the scoreboard held (IN_SCORE), ends the rep "afk": a row (why: idle|scoreboard, phase),
// no Progress.Record (no try, no stage, no park count, no hint), out of the score (coach.tradeafk). The bots stop,
// the killer hides, and the result line says "PAUSED: menu open, rep not counted" until his next input (the
// scoreboard closed): the session's clock gets the time since his last input back (DrillCore Started, as the
// strafe drill), the same spot and try starts again, its cue ResumeS after that input, and its row logs "afk_s".
// F6/F7 while paused do the same (their rep). Self-test: the rep after TestAfkTries counted ones, once, the bot
// playing him gives no input and its cue waits past AfkS, so it pauses in Wait; TestAwayS later it is back.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const string AfkResult = "afk";
    const float AfkS = 2f;           // no input this long in Wait or Live: he is away
    const float ResumeS = 1.5f;      // back: the rep's cue this long after his input
    const int TestAfkTries = 4;      // self-test: the rep after this many counted ones is away
    const float TestAwayS = 1f;      // ... and comes back this long after the pause

    float _lastInput, _awayFrom, _awayAt;   // his last input; paused: his last input before it, when it paused
    float? _resumeAt;                // back: the next rep's cue comes ResumeS after this
    string _awayWhy = "";
    double _afkS;                    // away before the next real row
    bool _away;
    int _testAfk;                    // self-test: 0 not yet, 1 the bot is away, 2 done

    /// <summary>Every tick: true while he is away (the rep paused), and the tick does nothing else.</summary>
    bool Away(float now)
    {
        if (_phase is Phase.Idle or Phase.Done) return false;
        var input = !_waiting && Input(now) && _testAfk != 1;  // Ready.cs Input: a key (not the scoreboard) or a turn
        if (input) _lastInput = now;
        var board = Board();
        if (_phase == Phase.Afk)
        {
            if (_d.Test && now - _awayAt >= TestAwayS) _testAfk = 2;  // back next tick
            if (input && !board) Back(now, resume: true);
            return true;
        }
        if (_away) Back(now, resume: false);  // F6/F7 left the pause
        if (_phase is not (Phase.Wait or Phase.Live) || _waiting) return false;
        var from = MathF.Max(_lastInput, _repStart);  // the rep's clock: the pause before it is no idle
        if (!board && now - from < AfkS) return false;
        Pause(now, board ? now : from, board ? "scoreboard" : "idle");
        return true;
    }

    /// <summary>The scoreboard held (his buttons; never in the self-test).</summary>
    bool Board() => !_d.Test && _d.Me()?.PlayerPawn.Value?.MovementServices is { } m
        && ((PlayerButtons)m.Buttons.ButtonStates[0] & PlayerButtons.Scoreboard) != 0;

    /// <summary>The rep ends "afk": its row, no record; the bots stop, the killer hides, the result line says PAUSED.</summary>
    void Pause(float now, float from, string why)
    {
        if (_progress is not { } p || Current is not { } s) return;
        var live = _phase == Phase.Live;
        (_phase, _away, _awayAt, _awayFrom, _awayWhy) = (Phase.Afk, true, now, from, why);
        Server.ExecuteCommand("bot_stop 1");
        HideHint();
        if (Killer() is { } k) Hide(k);
        _d.Trace($"away ({why}, last input {now - from:0.0}s ago, {(live ? "live" : "wait")}): the rep and the clock wait");
        _d.Row(new Dictionary<string, object?>
        {
            ["spot"] = p.Current + 1, ["lap"] = p.Lap, ["label"] = s.Label, ["result"] = AfkResult, ["traded"] = false,
            ["run"] = p.Run, ["stage"] = p.StageNow, ["band"] = s.Band, ["why"] = why, ["phase"] = live ? "live" : "wait",
            ["idle_s"] = Math.Round(now - from, 2), ["secs"] = _cueT is { } t ? Math.Round(now - t, 2) : null,
        }.Concat(SwingFields()).ToDictionary(kv => kv.Key, kv => kv.Value));
        _d.Flash($"PAUSED: {(why == "idle" ? "menu" : "scoreboard")} open, rep not counted", 3600f);
    }

    /// <summary>Back (his input, or F6/F7): the clock gets the time since his last input back; on his input the same
    /// rep again, its cue ResumeS after it.</summary>
    void Back(float now, bool resume)
    {
        var gone = now - _awayFrom;
        _away = false;
        _afkS += gone;
        if (!_d.Test && _d.Started is { } t0) _d.Started = t0 + gone;  // a self-test's clock is game time (Played.cs)
        _d.Trace($"back after {gone:0.0}s ({_awayWhy}): the same rep again, the clock goes on");
        _d.Flash("", 0f);
        if (!resume) return;
        _resumeAt = now;
        Restart(skip: false);
    }

    /// <summary>The rep's clock starts (Ready.cs Clock): after a pause the cue ResumeS after his input; the
    /// self-test's away rep holds its cue past AfkS, so it pauses in Wait.</summary>
    void ResumeCue(float now)
    {
        if (_resumeAt is { } b) _cueAt = MathF.Max(b + ResumeS, now + CueMinS);
        _resumeAt = null;
        if (!_d.Test || _testAfk != 0 || _progress?.Tries.Sum() != TestAfkTries) return;
        _testAfk = 1;
        _cueAt = now + AfkS + 1f;
        _d.Trace("self-test: the bot playing him is away this rep");
    }

    /// <summary>The next real row's afk_s (null: no pause before it), then cleared.</summary>
    Dictionary<string, object?> AfkRow()
    {
        var r = new Dictionary<string, object?> { ["afk_s"] = _afkS > 0 ? Math.Round(_afkS, 1) : null };
        _afkS = 0;
        return r;
    }
}
