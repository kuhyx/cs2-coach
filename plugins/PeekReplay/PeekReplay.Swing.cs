// Swing reps (coach.peekswing, [1797710777-0]): a spot he lost while moving (Spot.Swing, his u/s at the first shot)
// starts him SWING_BACK_S back along his own path. He is frozen and the killer held for SwingHoldS, then both
// go; a win there counts only on a counter-strafe (FirstStop "counter"): a still or released win is WonNoCounter.
// HUD budget: the footer's text is replaced, no line is added. Nade spots (Prep) are none.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string WonNoCounter = "won_nocounter";
    const float SwingHoldS = 1f;          // frozen (and the killer held) this long
    bool _swingFrozen;
    bool _testSwung;                      // self-test: a swing win was refused; the next ones are told counter-strafed

    bool SwingRep => Current is { Swing: > 0 } s && !NadeSpot(s);

    /// <summary>In Place, after Vary: a swing rep holds him and the killer for SwingHoldS.</summary>
    void SwingStart(CCSPlayerController me)
    {
        if (!SwingRep) return;
        _timing = _timing with { JitterS = Math.Max(0f, _timing.JitterS), HoldS = Math.Max(_timing.HoldS, SwingHoldS) };
        if (_d.Test) return;  // the bot playing me walks its path
        Game.Freeze(me, true);
        _swingFrozen = true;
    }

    /// <summary>Every tick: he goes once the hold is over (or the rep is).</summary>
    void SwingTick(CCSPlayerController? me, float now)
    {
        if (!_swingFrozen) return;
        if (_phase == Phase.Replay && SwingRep && RepSince(now) < _timing.HoldS) _inputAt = now;  // held: no pause (Freeze.cs)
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
        var no = SwingRep && _first.Class != "counter" && !(_d.Test && (_testSwung || TestHeldCounter));
        _testSwung |= _d.Test && no;
        return no;
    }

    /// <summary>These results are never a counted head-first win.</summary>
    static bool NoCount(string result) => result is WonFollowup or WonNoCounter;

    string? SwingTold(string result) => result == WonNoCounter ? "WON, no counter-strafe: not counted" : null;

    string SwingFooter(string footer) => SwingRep ? $"SWING: tap, then click · {DrillKit.Clock(_d.SecondsLeft())} left" : footer;

    Dictionary<string, object?> SwingRow()
    {
        var swing = SwingRep;
        return new()
        {
            ["swing"] = swing, ["swing_speed"] = swing ? Current!.Swing : null,
            ["swing_hold_s"] = swing ? Math.Round(_timing.HoldS, 2) : null,
            ["test_counter"] = _d.Test && (_testSwung || TestHeldCounter) && swing,
        };
    }
}
