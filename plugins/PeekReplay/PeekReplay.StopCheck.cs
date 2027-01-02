// PeekReplay: a stop-check rep after a run of moving first shots, idea 1797601701-2 (review 1797601701: 8 moving
// first shots in 14 reps, rows 217 to 230, after losses in a row; his note: "I was rushing and not thinking about
// stopping"). Builds on idea 1797596495-2 (a lost spot comes again) and idea 1797597201-0 (a moving win doesn't clear).
// - Trigger: a spot's own last 4 reps (not AFK ones) hold 2 moving first shots (_moved: "m" a moving one, "." the
//   rest; the self-test: 1).
// - The rep keeps the killer at his path's start (the path clock waits: RepSince, CheckS) until he has stood
//   still (under CheckSpeed u/s) for CheckStillS in a row, or CheckMaxS. A moving first shot meanwhile ends it.
// - A moving first shot in that rep, won or lost, is "moving_again": a loss (Loss, Miss.cs; hints, jitter), never a win.
//   A still one clears the spot's window, so the next rep is a plain one; a moving one keeps it, so the check comes again.
// - HUD budget: the instruction line (the footer, Screen.cs) of that rep says "STOP CHECK: stand still, then peek", in its
//   place: no new line, no flash. The result line says "MOVING AGAIN: ..." in place of the LOST line.
// Every row: "stop_check" (a check rep), "stop_check_s" (its hold, s; null: none). A hot reload forgets the windows.
// Self-test: a spot's first moving shot makes its next rep the check, pushed (moving_again) once; the next one is held still.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string MovingAgain = "moving_again";
    const float CheckStillS = 0.4f, CheckSpeed = 5f, CheckMaxS = 10f;

    readonly Dictionary<string, string> _moved = new();  // spot label -> its last 4 reps' first shots: m moving, . not
    bool _stopCheck, _testAgain;                         // this rep is a check; self-test: one ended moving_again
    float? _stillSince, _checkDone;

    /// <summary>A rep placed (ResetStop): whether it is a check, and the self-test's staging of it.</summary>
    void ResetCheck()
    {
        _stillSince = _checkDone = null;
        _stopCheck = _d.On("stop_check") && Current is { } s && _moved.GetValueOrDefault(s.Label, "").Count(c => c == 'm') >= (_d.Test ? 1 : 2);
        if (_d.Test && _stopCheck) _testPush = !TestAfk && !_testAgain;
    }

    /// <summary>The check's hold so far, s: the killer's path and the timeout run on the rep less it.</summary>
    float CheckS(float now) => _stopCheck ? Math.Min((_checkDone ?? now) - _repStart, CheckMaxS) : 0f;

    /// <summary>Seconds into the replay (the rep less a check's hold): the killer's path and the timeout run on it.</summary>
    float RepSince(float now) => now - _repStart - CheckS(now);

    /// <summary>Every tick of a rep: true while the killer is held back (he hasn't stood still yet).</summary>
    bool Checking(CCSPlayerController me, CCSPlayerController bot, float now)
    {
        if (!_stopCheck || _checkDone != null || _phase != Phase.Replay || Current is not { } s) return false;
        if (_first.Speed != null && Moving)
        {
            EndRep("lost");  // StopEnd: moving_again
            return true;
        }
        _stillSince = Game.Speed(me) < CheckSpeed ? _stillSince ?? now : null;
        if (now - (_stillSince ?? now) >= CheckStillS || now - _repStart >= CheckMaxS)
        {
            _checkDone = now;
            _d.Trace($"stop check: still after {now - _repStart:0.00} s");
            return false;
        }
        _engageAt = null;  // his shots meanwhile don't call the killer
        Game.Move(bot, KillerAt(s, now));
        return true;
    }

    /// <summary>EndRep's first step: a check rep's moving first shot turns a win or a loss into moving_again; the spot's window.</summary>
    string StopEnd(string result)
    {
        if (result == Afk || Current is not { } s) return result;
        var m = _first.Speed != null && Moving;
        var again = _stopCheck && m && result is "won" or "lost";
        var past = _stopCheck && _first.Speed != null && !m ? "" : _moved.GetValueOrDefault(s.Label, "") + (m ? "m" : ".");
        _moved[s.Label] = past.Length > 4 ? past[^4..] : past;
        _testAgain |= _d.Test && again;
        return again ? MovingAgain : result;
    }

    /// <summary>The flash's headline (Told) for moving_again.</summary>
    string? CheckTold(string result) => result == MovingAgain ? $"MOVING AGAIN ({_first.Why()}): stop first, then peek" : null;

    /// <summary>The instruction line of a check rep (HudBody), else null.</summary>
    string? CheckHud() => _stopCheck ? "STOP CHECK: stand still, then peek" : null;

    Dictionary<string, object?> CheckRow() => new()
    {
        ["stop_check"] = _stopCheck, ["stop_check_s"] = _stopCheck ? Math.Round(CheckS(Server.CurrentTime), 2) : null,
    };
}
