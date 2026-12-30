// StrafeFlow: his own pace, no cues (review 1797522918: he asked for the "flow of counter strafe ... how
// long I can keep it up", and his 27 peak-0 stops look like his own A-D rhythm run against the cue
// timer). Session "pace": "self" (the coach's default); "cue" keeps the cued drill for reaction work.
// No A/D or STOP cue, no beep, no rest: each time he runs A or D and taps the other key, that stop is
// judged from the tap:
//   clean      under the limit within SelfStopS (0.15 s) of the tap, and still under SelfHoldS (0.1 s)
//              later, before his next strafe
//   slow       under, but later than SelfStopS
//   overshoot  over the limit again before SelfHoldS
//   late       not under LateS after the tap
//   let_go     under the limit with no counter tap: he only let go of the run key
//   late_tap   a counter tap after he had already slowed under AtSpeed x Top (he let go, then tapped:
//              the review's 65 of 66 "clean" stops) more than GapGreenMs after the run key went up (a
//              roll within it is a tap, Peak.cs): not clean, streak 0, judged once he is under the limit
//              (Late.cs); it counts as a stop from speed (_cueSpeed = the run's peak). The HUD says LATE and the gap.
// A stop needs a run that peaked at SyncPeak x Top (0.85, Peak.cs) since the last one; a counter tap
// from a slower run (still over the limit), or any stop from a run that peaked under SyncPeak but at
// AtSpeed, is a short run, not judged (Saved.Short, the row's "short"). Streak and
// best as in cue mode; no levels, no level window, no colored sign. The HUD is the last result alone, as
// big text under the crosshair (one sentence, StrafeFlow.Big.cs). Each stop row says
// "pace" ("cue" or "self"); in a self row react_ms and level_best are null, sounds is its result's (Ding.cs) and gap_ms is the gap to the tap (Gap.cs).
// Self-test: the session's "self_after" switches it to self pace after that many (cue) stops. Its bot
// runs TestRunS at Top, taps the counter key and stops dead; its runs 3 and 4 it only lets go, its
// third run is a short one at TestShortTop x Top; its runs 7 to 9 are late taps (the roll prompt, Prompt.cs).
// Its run 3 it makes twice, first from the side of its last stop: skipped, "NOW A" (Turn.cs).
// Its run 10 is cut to 0 u/s with no key down, as by a wall: not judged (Block.cs), and
// its run 11 is from that side again, the one still due.
using CounterStrikeSharp.API.Core;
using DrillCore;
using Vector3 = System.Numerics.Vector3;

namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    const float SelfStopS = 0.15f;    // under the limit this soon after his tap: clean
    const float SelfHoldS = 0.1f;     // and still under it this long
    const float TestRunS = 0.6f;      // self-test: each run this long at speed
    const float TestStillS = 0.8f;    // then this long stopped
    const float TestTapS = 0.1f;      // its counter tap this long
    const float TestShortTop = 0.5f;  // its short run at this share of Top
    const float TestLateTop = 0.6f;   // its late tap: slowed to this share of Top (under AtSpeed) ...
    const float TestLateS = 0.05f;    // ... for this long after the run, then it taps
    const int TestLateRun = 7;        // the first run of its LateAfter late taps in a row
    const float TestLateFall = 25f;   // slowing to it by this a tick, as friction does (not a block)
    const int TestBlockRun = 10;      // its run stopped dead with no counter key: blocked
    const string SelfIntro = PressLift + "\nPART 1: MOVE ONLY, no shooting. Run A and D in turn, tap the other key to stop dead. STREAK: clean stops in a row";

    int _run;                          // the run key held alone last (+1 D, -1 A, 0 none yet)
    float _botAt = -1f;                // self-test: its run began then
    int _botRun, _botDir = 1;          // self-test: its runs so far, this run's way
    bool _botWrong;                    // self-test: its run from the wrong side is made

    /// <summary>His own pace: the session's, or the self-test's after its cue stops.</summary>
    bool Self(Session s) => s.Pace == "self" || s.SelfAfter > 0 && _n.Stops >= s.SelfAfter;

    /// <summary>His next run is his own: nothing running.</summary>
    void Free(float now)
    {
        _phase = Phase.Move;
        _d.Started ??= DrillKit.Now();  // the clock from his first run, as from the first cue
        _peak = 0;
        _underAt = _counterAt = _releaseAt = null;
        _keysSeen = true;
    }

    /// <summary>A tick at his own pace: his run, his counter tap, the stop judged from it.</summary>
    void SelfTick(CCSPlayerController me, Session s, float now, float v)
    {
        var keys = Keys(me);
        var tapped = _run != 0 && (keys & ~_keys & KeyOf(-_run)) != 0;
        _keys = keys;
        var fell = Fell(now, v, keys);  // every tick (StrafeFlow.Block.cs)
        Draw(me);  // the result, or the key to tap (Big.cs, Prompt.cs)
        PromptTick(keys, v, s.Limit);  // which run the prompt is about (Prompt.cs)
        if (_phase == Phase.Rest) { if (now >= _nextAt) Free(now); return; }
        if (_phase == Phase.Stop) { GapWatch(keys, now); Judging(s, now, v); }
        else if (_run != 0)
        {
            _peak = MathF.Max(_peak, v);
            _releaseAt = (keys & KeyOf(_run)) != 0 ? null : _releaseAt ?? now;
            if (fell) Block(s);  // something stopped him, not he
            var fast = _peak >= SyncPeak * s.Top;  // StrafeFlow.Peak.cs
            if (Other(s) && fast && (tapped || v <= s.Limit)) Skip(s);
            else if (tapped && fast) Roll(s, now, v);  // a tap, or late_tap (Peak.cs)
            else if (tapped && v > s.Limit || Near(s) && (tapped || v <= s.Limit)) Short();
            else if (fast && v <= s.Limit) LetGo(s, now);
        }
        if (keys == KeyOf(1) || keys == KeyOf(-1)) _run = keys == KeyOf(1) ? 1 : -1;
    }

    /// <summary>His counter tap after a run at speed: the stop is timed from it.</summary>
    void Tap(float now, float v)
    {
        _phase = Phase.Stop;
        _dir = _run;
        _stopAt = now;
        _counterAt = now;
        _cueSpeed = v;
        _underAt = null;
    }

    /// <summary>A counter tap from a run under SyncPeak, or a stop from a run under it but at AtSpeed: not judged.</summary>
    void Short()
    {
        _n.Short++;
        PromptShort();
        _d.Trace($"short run ({_peak:0} u/s): not judged, {_n.Short} so far");
        _peak = 0;
    }

    /// <summary>Under the limit with no counter tap: let_go, timed from the run key's release.</summary>
    void LetGo(Session s, float now)
    {
        _dir = _run;
        _stopAt = _releaseAt ?? now;
        _underAt = now;
        _cueSpeed = _peak;
        Judge(s, now, "let_go", now - _stopAt);
    }

    /// <summary>After his tap: clean, slow, overshoot or late.</summary>
    void Judging(Session s, float now, float v)
    {
        if (LateWait(s, now, v)) return;  // a late tap waits for him under the limit (Late.cs)
        if (_underAt == null && v <= s.Limit) _underAt = now;
        if (_underAt is { } u)
        {
            if (v > s.Limit) Judge(s, now, "overshoot", u - _stopAt);
            else if (now - u >= SelfHoldS) Judge(s, now, u - _stopAt <= SelfStopS ? "clean" : "slow", u - _stopAt);
        }
        else if (now - _stopAt > LateS) Judge(s, now, "late", null);
    }

    /// <summary>The stop row's pace; a self row has no cue, so no reaction, gap or level best; its result's sound.</summary>
    void SelfRow(Dictionary<string, object?> row, bool self)
    {
        row["pace"] = self ? "self" : "cue";
        if (!self) return;
        row["react_ms"] = row["level_best"] = null;
        Ding(row);  // his result's sound, this tick (Ding.cs)
        row["gap_ms"] = _tapGapMs;  // the key gap, not a cue gap (StrafeFlow.Gap.cs)
        row["release_ms"] = _releaseMs;
        row["short"] = _n.Short;
        row["blocked"] = _n.Blocked;
        AimRow(row);  // the gap target (Target.cs)
        LateRow(row);  // a late tap's tap_v and under_ms (Late.cs)
    }

    /// <summary>Self-test at its own pace: runs TestRunS each way in turn, then a dead stop on a
    /// counter tap, or its runs 2 and 3 a let-go (the second brings the prompt); its second run is a short one.</summary>
    void SelfBot(CCSPlayerPawn pawn, Session s, float now)
    {
        if (_phase == Phase.Rest) { _testKeys = 0; return; }
        if (_botAt < 0 || now - _botAt >= TestRunS + TestStillS)
        {
            if (_botRun == 3 && !_botWrong) _botWrong = true;  // that was the wrong side: run 3 again
            else if (_botAt >= 0) _botRun++;
            (_botAt, _botDir) = (now, _botRun == TestBlockRun + 1 ? _botDir : -_botDir);
        }
        var t = now - _botAt;
        if (t < TestRunS)
        {
            var (_, rx, ry) = Offset(pawn, _cx, _cy);
            var o = pawn.AbsOrigin!;
            var speed = (_botRun == 2 ? TestShortTop : 1f) * s.Top * _botDir;
            _testKeys = KeyOf(_botDir);
            _pin ??= new Vector3(o.X, o.Y, o.Z);
            pawn.Teleport(_pin, null, new Vector3(rx * speed, ry * speed, 0));
            return;
        }
        if (_botRun is >= TestLateRun and < TestLateRun + LateAfter)  // lets go, slows under AtSpeed x Top, then taps
        {
            var (_, lx, ly) = Offset(pawn, _cx, _cy);
            var slow = t < TestRunS + TestLateS;
            _testKeys = slow || t >= TestRunS + TestLateS + TestTapS ? 0 : KeyOf(-_botDir);
            var down = MathF.Max(TestLateTop * s.Top, s.Top - TestLateFall * (1 + MathF.Floor((t - TestRunS) * 64)));
            pawn.Teleport(null, null, slow ? new Vector3(lx, ly, 0) * (down * _botDir) : Vector3.Zero);
            return;
        }
        if (_botRun is 3 or 4) { _testKeys = 0; return; }  // lets go twice in a row (the prompt): it slows on its own
        if (_botRun == TestBlockRun) { _testKeys = 0; pawn.Teleport(null, null, Vector3.Zero); return; }  // a wall
        _testKeys = t < TestRunS + TestTapS ? KeyOf(-_botDir) : 0;
        pawn.Teleport(null, null, Vector3.Zero);
    }
}
