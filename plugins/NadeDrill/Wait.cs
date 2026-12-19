// NadeDrill: the wait for a retest once no other spot is left (review 1797711069: spot 4 left on
// misses with every other spot done, and its comeback waited Tally.RetestWaitS, then 90 s, with a
// knife in his hand while the HUD kept the last spot's stale lines, "2/4 T B Rush… MARKS"; he wrote
// "no flash no marks no nothing"). Now a comeback waits Tally.ComebackWaitS (10 s) at most, a plain
// retest RetestWaitS (30 s); over the wait he holds the retest's nade (Game.Equip, `use`) and the
// HUD's text is the countdown alone, "NEXT: 4/4 CT A Car Bottom from the exact angles in 8 s" (a
// plain retest's "blind, from memory") over the score and the clock: it replaces the drill's
// lines, no flash on top. The retest's first row says "wait_s": the seconds he waited (null: none).
using CounterStrikeSharp.API;
using DrillCore;

namespace NadeDrill;

public sealed partial class NadeDrill
{
    float? _waitFrom, _waitUntil;   // this wait's start and end (game time); none: no wait
    double? _waitS;                 // the next row's wait_s

    /// <summary>A wait of `wait` s for the retest due first: his nade in his hand, the countdown.</summary>
    void WaitFor(float wait)
    {
        var now = Server.CurrentTime;
        (_waitFrom, _waitUntil) = (_waitFrom ?? now, now + wait);
        if (_d.Session is not { } session || _tally?.Soonest() is not { } due || due.Spot >= session.Spots.Count) return;
        if (_d.Me() is not { PawnIsAlive: true } me) return;
        var s = session.Spots[due.Spot];
        Game.Equip(me, s.Start(false));
        AddTimer(0.1f, () => { if (me.IsValid) me.ExecuteClientCommandFromServer($"use {s.Weapon}"); });
    }

    /// <summary>StartRep goes on: a retest taken (`took`) after a wait gets its wait_s.</summary>
    void Waited(bool took)
    {
        if (took && _waitFrom is { } from) _waitS = Math.Round(Server.CurrentTime - from, 1);
        (_waitFrom, _waitUntil) = (null, null);
    }

    /// <summary>The row's "wait_s", then cleared.</summary>
    double? WaitS()
    {
        var w = _waitS;
        _waitS = null;
        return w;
    }

    /// <summary>Over the wait: the countdown to the retest due first, else null.</summary>
    string? WaitHud()
    {
        if (_waitUntil is not { } until || _phase != Phase.Pause || _d.Session is not { } session
            || _tally?.Soonest() is not { } due || due.Spot >= session.Spots.Count) return null;
        var how = due.Comeback ? "from the exact angles" : "blind, from memory";
        var left = MathF.Max(0f, until - Server.CurrentTime);
        return $"NEXT: {due.Spot + 1}/{session.Spots.Count} {session.Spots[due.Spot].Label} {how} in {MathF.Ceiling(left):0} s\n"
               + _tally.Footer(_d.SecondsLeft());
    }
}
