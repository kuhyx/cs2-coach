// saw_s is his first sight of the killer: the first tick 2 of 3 eye traces reach his head, neck and shoulder
// (Seen.cs), or his first hit on him (NoteHit), whichever comes first; Game.Spotted only where the server has no trace. A rep with
// a hit is never missed_unseen, and a long swing's killer clock (TradeDrill.Sight.cs Watched) starts from the same
// saw_s. Every rep row logs "saw_by" (trace|hit|spotted; null never saw him), coach.tradeseen.
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    string? _sawBy;

    void ResetSeen() => _sawBy = null;

    /// <summary>Live, each tick (Watch): the first tick he sees the killer, not on the self-test's staged miss.</summary>
    void WatchSeen()
    {
        if (_sawS != null || _testMiss || _d.Me() is not { } me || Killer() is not { } k) return;
        var trace = Seen.HeadVisible(me, k);
        if (trace ?? Game.Spotted(k, me)) NoteSaw(trace == null ? "spotted" : "trace");
    }

    /// <summary>His first hit on the killer: he saw him, whatever the traces say (OnHurt).</summary>
    void HitSaw()
    {
        if (_sawS == null) NoteSaw("hit");
    }

    void NoteSaw(string by) => (_sawS, _sawBy) = (SinceCue(), by);

    /// <summary>The row's saw_by (LateFields).</summary>
    Dictionary<string, object?> SeenFields() => new() { ["saw_by"] = _sawBy };
}
