// saw_s is his first sight of the killer: the first tick 2 of 3 eye traces reach his head, neck and shoulder
// (Seen.cs), or his first hit on him (NoteHit), whichever comes first; Game.Spotted only where the server has no trace. A rep with
// a hit is never missed_unseen, and a long swing's killer clock (TradeDrill.Sight.cs Watched) starts from the same
// saw_s. Every rep row logs "saw_by" (trace|hit|spotted; null never saw him), coach.tradeseen.
// Review 1797865499 (Bombsite A: a steady 1.1 s from saw_s to first_shot_s, and the rows could not tell a sliver of
// him through a gap from a clear shot walked past): at saw_s the row logs "saw_pos" (his feet), "saw_view_off_deg"
// (his view off the killer's head, Cue.cs OffDeg) and "saw_traces_of_3" (how many of the 3 traces were clear: 2 a
// sliver, 3 all of him; a hit's can be fewer; null: no trace on this server), and at his first shot "shot_pos" (his
// feet). Rows only, nothing on screen.
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    string? _sawBy;
    double[]? _sawPos, _shotPos;
    float? _sawOff;
    int? _sawTraces;

    void ResetSeen() => (_sawBy, _sawPos, _shotPos, _sawOff, _sawTraces) = (null, null, null, null, null);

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

    void NoteSaw(string by)
    {
        (_sawS, _sawBy) = (SinceCue(), by);
        if (_d.Me() is not { } me) return;
        (_sawPos, _sawOff) = (Feet(me), OffDeg(me, Killer()));
        _sawTraces = Killer() is { } k ? Seen.ClearTraces(me, k) : null;
    }

    /// <summary>His first shot of the rep: where he stood (OnFire).</summary>
    void NoteShotPos(CCSPlayerController? me) => _shotPos ??= me == null ? null : Feet(me);

    static double[]? Feet(CCSPlayerController p) => p.PlayerPawn.Value?.AbsOrigin is { } o
        ? [Math.Round(o.X, 1), Math.Round(o.Y, 1), Math.Round(o.Z, 1)] : null;

    /// <summary>The row's sight fields: what said he saw him, from where, how far off and how clear (LateFields).</summary>
    Dictionary<string, object?> SeenFields() => new()
    {
        ["saw_by"] = _sawBy, ["saw_pos"] = _sawPos, ["saw_view_off_deg"] = _sawOff, ["saw_traces_of_3"] = _sawTraces,
        ["shot_pos"] = _shotPos,
    };
}
