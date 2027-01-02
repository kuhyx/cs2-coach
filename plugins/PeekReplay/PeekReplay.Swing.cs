// Swing reps (coach.peekswing, [1797710777-0]): a spot he lost while moving (Spot.Swing, his u/s at the first shot)
// starts him SWING_BACK_S back along his own path. He is frozen and the killer held for SwingHoldS, then both
// go; a win there counts only on a counter-strafe (FirstStop "counter"): a still or released win is WonNoCounter.
// The clocks start when he is let go (idea 1798832836-2; review 1798832836: the killer's 0.6 s reaction ran during
// the 1 s freeze, he fired 0.33 s after it, and first sight was logged at tick 0 with him 134° behind the view):
// no reaction to seeing or hearing him before the hold is over, and his first sight (sight_gt, so trigger_s and
// sight_dyaw) waits for it and for the head within ScreenDeg of his view sideways, i.e. on his screen. The angle
// at the start is "start_dyaw" (+: LEFT); from SwingTurnDeg on, the sentence before the rep says which way to turn.
// HUD budget: the footer's text is replaced, no line is added.
using System.Numerics;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string WonNoCounter = "won_nocounter";
    const float SwingHoldS = 1f;          // frozen (and the killer held) this long
    const double ScreenDeg = 50;          // a head this far to one side of his view is still on his screen
    const double SwingTurnDeg = 45;            // a killer starting this far to one side: the sentence says to turn
    bool _swingFrozen;
    double? _startDyaw;                   // the killer's head against his view at a swing rep's start
    string? _swingHud;                    // the sentence before this rep
    bool _testSwung;                      // self-test: a swing win was refused; the next ones are told counter-strafed

    bool SwingRep => Current is { Swing: > 0 };

    /// <summary>In Place, after Vary: a swing rep holds him and the killer for SwingHoldS.</summary>
    void SwingStart(CCSPlayerController me)
    {
        (_startDyaw, _swingHud) = (null, null);
        if (!SwingRep) return;
        _startDyaw = StartYaw(Current!);
        _swingHud = SwingHud();
        _timing = _timing with { JitterS = Math.Max(0f, _timing.JitterS), HoldS = Math.Max(_timing.HoldS, SwingHoldS) };
        if (_d.Test) return;  // the bot playing me walks its path
        Game.Freeze(me, true);
        _swingFrozen = true;
    }

    /// <summary>The yaw from his start view to the killer's head at his path's start (+: LEFT), from the spot's
    /// own data: the pawns may not be placed yet.</summary>
    double? StartYaw(Spot s)
    {
        if (s.Me.Pos is not { Length: 3 } p || s.Me.Ang is not { Length: 2 } a) return null;
        var q = KillerAt(s, _repStart);
        return Offset(new Vector3(p[0], p[1], p[2] + EyeZ), a[0], a[1], new Vector3(q.X, q.Y, q.Z + EyeZ)).Yaw;
    }

    bool SwingHeld(float now) => SwingRep && RepSince(now) < _timing.HoldS;

    /// <summary>Whether this tick may be his first sight (FirstSight): on a swing rep only once he is let go and
    /// the head is on his screen.</summary>
    bool MaySee(CCSPlayerController me, CCSPlayerController bot, float now) =>
        !SwingRep || (!SwingHeld(now) && HeadOffset(me, bot) is { } o && Math.Abs(o.Yaw) <= ScreenDeg);

    /// <summary>When a shot of his is heard: on a swing rep not before he is let go.</summary>
    float HeardAt(float now) => SwingRep ? Math.Max(now, _repStart + _timing.HoldS) : now;

    /// <summary>Every tick: he goes once the hold is over (or the rep is).</summary>
    void SwingTick(CCSPlayerController? me, float now)
    {
        if (!_swingFrozen) return;
        if (_phase == Phase.Replay && SwingHeld(now)) _inputAt = now;  // held: no pause (Freeze.cs)
        else SwingFree(me);
    }

    void SwingFree(CCSPlayerController? me = null)
    {
        if (!_swingFrozen) return;
        _swingFrozen = false;
        if ((me ?? _d.Me()) is { } m) Game.Freeze(m, false);
    }

    /// <summary>A win on a swing spot without a counter-strafe: not counted.</summary>
    bool SwingJudge()
    {
        return _d.On("counter_strafe") && SwingRep && _first.Class != "counter" && !(_d.Test && (_testSwung || TestHeldCounter));
    }

    /// <summary>These results are never a counted head-first win.</summary>
    static bool NoCount(string result) => result is WonFollowup or WonNoCounter;

    string? SwingTold(string result) => result == WonNoCounter ? "WON, no counter-strafe: not counted" : null;

    string? SwingHud() => !SwingRep ? null : _startDyaw is { } y && Math.Abs(y) >= SwingTurnDeg
        ? $"Turn {(y > 0 ? "LEFT" : "RIGHT")}: {_progress!.Heads}" : "SWING: tap, then click";  // the HUD's sentence before a swing rep (PeekReplay.Big.cs)

    /// <summary>The row's swing fields. Self-test: only a refused win whose result stayed WonNoCounter (after OffJudge)
    /// tells the next ones counter-strafed (e2e 2026-12-22: the staged off-script rep turned the refused one into
    /// off_script, so no row ended won_nocounter and every later swing win was told counter-strafed).</summary>
    Dictionary<string, object?> SwingRow(string result)
    {
        _testSwung |= _d.Test && result == WonNoCounter;
        var swing = SwingRep;
        return new()
        {
            ["swing"] = swing, ["swing_speed"] = swing ? Current!.Swing : null,
            ["swing_hold_s"] = swing ? Math.Round(_timing.HoldS, 2) : null,
            ["start_dyaw"] = swing ? _startDyaw : null, ["swing_hud"] = swing ? _swingHud : null,
            ["test_counter"] = _d.Test && (_testSwung || TestHeldCounter) && swing,
        };
    }
}
