// The reaction clock starts when the bot is really in sight (review 1798650060: three kills at Connector vs Bombsite A
// were "prefire", no win, at 0.08, 0.03 and 0.036 s, though a trace from his eye had been clear for 0.25 s or more, the
// bot 6 to 9 degrees off the crosshair: he reacted, the game's Spotted flag was late). Builds on ideas 1797508443-2
// (a prefire is no win) and 1797862536-2 (a hit bot was seen, StrafeDrill.Hit.cs). The first trace clear to the bot's
// chest, or else to its head (a peek over a box shows only that), with the head under ViewDeg off his crosshair, sets
// _seenAt; Spotted still does where it is first (StrafeDrill.cs OnTick), so the earlier of the two counts. Until then
// Look (StrafeDrill.Blocked.cs) traces every SeekS, not every LookS, so the clock is at most that late. On the row
// "saw_by" is "trace", and "sight_n"/"sight_clear" still count the chest traces alone. A rep whose clock began with his
// hit (from the bot's appearing, often out of sight) now has a shorter react_s, every other one the same or a longer.
// The log says when he came in sight and what the traces cost the server.
using System.Diagnostics;
using System.Numerics;
using CounterStrikeSharp.API.Core;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float SeekS = 0.1f;     // a trace to the bot this often until he is seen
    const float ViewDeg = 40f;    // the bot's head this near his crosshair is on his screen
    bool _traceSeen;  // this rep's bot was seen first by a trace
    double _lookMs;   // what this rep's looks took so far

    void ResetInSight() => (_traceSeen, _lookMs) = (false, 0);

    /// <summary>Look, as he walks in: `chest`, the trace to it was clear; else, while he is not seen yet, one to the head.</summary>
    void InSight(CCSPlayerController me, CCSPlayerController bot, Vector3 feet, bool chest, float now, long began)
    {
        var clear = chest || (_seenAt == null && Los.Clear(me, feet with { Z = feet.Z + Los.EyeZ }) == true);
        _lookMs += Stopwatch.GetElapsedTime(began).TotalMilliseconds;
        if (!clear) return;
        TowardSeen(me, bot);  // where he is, the first time (StrafeDrill.Toward.cs)
        if (_seenAt != null || OffDeg(me, bot, out _) is not { } off || off >= (_wide == true ? WideViewDeg : ViewDeg)) return;
        (_seenAt, _traceSeen) = (now, true);
        _d.Trace($"in sight {now - _shownAt:0.00} s after he came, {off:0.0} deg off ({(chest ? "chest" : "head only")}), {_looks} looks took {_lookMs:0.000} ms");
    }
}
