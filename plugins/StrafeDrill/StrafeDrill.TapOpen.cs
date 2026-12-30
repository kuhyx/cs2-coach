// The spot of the tap-and-click reps (StrafeDrill.Taps.cs, StrafeDrill.TapBack.cs) has open space in front (idea 1798650748-1).
// It was the one nearest TapMidDist by its recorded distance alone: that chose CTSpawn vs CTSpawn (555 u), a lane between
// crates with a box in the way, where TapPlace's 300 u minimum holds the bot back as soon as he strafes. So the map is
// asked: TapReach (where the bot would stand, short of a wall) along the spot's recorded view, from the start and from
// TapSideU to its left and right. A side point behind a wall is no place to stand: it is as far as his body gets
// (StrafeEnd), so a spot beside a wall counts by the room he has. All three at least TapOpenU: open, and the open spot
// nearest TapMidDist is taken. None open: the one whose shortest reach is the longest. A reach ends at the spot's own
// distance, so a spot nearer than TapOpenU is never open.
// Chosen once for the session's spots, at the first rep start with him in (the map is up then); a hot reload reads the spots
// again and chooses again. Without his pawn yet: by distance, not kept (no rep starts then). A trace that fails counts as
// open, so without traces the old choice stays.
// His console has one line with the three reaches, the server log every spot's and the time it took. The first tap row after
// the choice has "tap_reach": [left, start, right]. Self-test: "test_reaches" too, every spot looked at as [spot from
// 1, dist, left, start, right], from which coach.strafetaps chooses again.
using System.Diagnostics;
using System.Numerics;
using CounterStrikeSharp.API.Core;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float TapOpenU = 400f;  // open: this much in front, from the start and from both sides
    const float TapSideU = 64f;   // the sides: this far left and right of the start

    List<Spot>? _openOf;  // the spots _openSpot was chosen from
    int _openSpot = -1;
    Dictionary<string, object?> _openRow = new();  // for the first tap row after the choice

    /// <summary>The spot of the tap reps: no seed, peeks or close pistol spot, open in front, the nearest to TapMidDist; -1: none.</summary>
    int TapSpot(List<Spot> spots)
    {
        if (ReferenceEquals(_openOf, spots)) return _openSpot;
        var can = Enumerable.Range(0, spots.Count).Where(i => spots[i] is { Seed: null, Peek: null, ClosePistol: false, Killer.Pos: { Length: 3 } }).ToList();
        if (can.Count == 0) return -1;
        float Off(int i) => MathF.Abs(spots[i].Dist - TapMidDist);
        if (_d.Me()?.PlayerPawn.Value is not { IsValid: true } pawn) return can.MinBy(Off);
        var watch = Stopwatch.StartNew();
        var reach = can.ToDictionary(i => i, i => TapReaches(spots[i], pawn));
        var ms = watch.Elapsed.TotalMilliseconds;
        var open = can.Where(i => reach[i].Min() >= TapOpenU).ToList();
        var best = open.Count > 0 ? open.MinBy(Off) : can.OrderByDescending(i => reach[i].Min()).ThenBy(Off).First();
        (_openOf, _openSpot) = (spots, best);
        _openRow = new() { ["tap_reach"] = reach[best] };
        if (_d.Test) _openRow["test_reaches"] = can.Select(i => new[] { i + 1, spots[i].Dist }.Concat(reach[i].Select(r => (float)r)).ToArray()).ToList();
        _d.Console($"tap and click at {spots[best].Label}: {string.Join(", ", reach[best])} u open in front, from {TapSideU:0} u left, the start and {TapSideU:0} u right"
                   + (open.Count > 0 ? "" : $" (no spot has {TapOpenU:0} at all three)"));
        _d.Trace($"tap spot {best + 1}: {open.Count} of {can.Count} open, {ms:0.0} ms: " + string.Join("; ", can.Select(i => $"{i + 1} {spots[i].Label} {spots[i].Dist:0} [{string.Join(" ", reach[i])}]")));
        return best;
    }

    /// <summary>The flat u in front of him along the spot's view, from TapSideU left, the start and TapSideU right.</summary>
    static int[] TapReaches(Spot s, CCSPlayerPawn pawn)
    {
        if (s is not { Me: { Pos: { Length: 3 } p, Ang: { Length: 2 } a }, Killer.Pos: { Length: 3 } k }) return new int[3];
        var (feet, yaw) = (new Vector3(p[0], p[1], p[2]), a[1] * MathF.PI / 180f);
        var far = MathF.Sqrt((k[0] - p[0]) * (k[0] - p[0]) + (k[1] - p[1]) * (k[1] - p[1]));
        var z = Math.Clamp(p[2] - MathF.Tan(a[0] * MathF.PI / 180f) * far, k[2] - TapSlackZ, k[2] + TapSlackZ);  // as TapPlace
        var left = new Vector3(-MathF.Sin(yaw), MathF.Cos(yaw), 0) * TapSideU;
        return new[] { TapSide(feet, left, pawn), feet, TapSide(feet, -left, pawn) }
            .Select(at => (int)MathF.Round(TapReach(pawn, V3(at), MathF.Atan2(p[2] - z, far), yaw, far))).ToArray();
    }

    /// <summary>His feet at that side, short of a wall.</summary>
    static Vector3 TapSide(Vector3 feet, Vector3 way, CCSPlayerPawn pawn)
    {
        try
        {
            return StrafeEnd(feet, way, pawn) with { Z = feet.Z };  // StrafeDrill.Cover.cs: his eye there
        }
        catch (Exception)
        {
            return feet;
        }
    }

    /// <summary>The first tap row after the choice: the reaches.</summary>
    Dictionary<string, object?> TapOpenRow()
    {
        var row = _openRow;
        _openRow = new();
        return row;
    }
}
