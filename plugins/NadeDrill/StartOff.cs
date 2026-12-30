// NadeDrill: a blind throw on the spot starts with the view turned 30 to 60 degrees to a side
// (kuhy's smokes review 1798454969). Facing looks straight at the landing point: 256 of the
// book's 597 lineups aim within 0.5 degrees of that yaw, so a blind pass there checked only the
// height (101 such throws of his: 88 left with the view moved under 1 degree sideways). Level,
// body upright (Game.Place's View.Set), the row's "start_off" (+ left). A lineup that itself aims
// off Facing gets the other side when the turn would end under Min from its aim.
using DrillCore;

namespace NadeDrill;

public static class StartOff
{
    public const float Min = 30f, Max = 60f;

    /// <summary>The turn from `facing` (+ left): `size` to the side asked, or the other one when
    /// that would start him under Min from the lineup's own yaw.</summary>
    public static float Turn(float facing, float? aim, float size, bool left)
    {
        var turn = left ? size : -size;
        return aim is { } a && MathF.Abs(View.Off(facing + turn, a)) < Min ? -turn : turn;
    }
}

public sealed partial class NadeDrill
{
    float? _startOff;
    bool _startLeft;   // self-test: the sides in turn, so both are thrown

    /// <summary>`start`, turned away on a blind throw he is placed for (not from spawn, not shown).</summary>
    Side Away(Spot s, Side start)
    {
        _startOff = null;
        if (_view != "blind" || s.Pos is not { Length: 3 } || start.Ang is not { Length: 2 } face) return start;
        var size = StartOff.Min + Random.Shared.NextSingle() * (StartOff.Max - StartOff.Min);
        var left = _d.Test ? _startLeft = !_startLeft : Random.Shared.Next(2) == 0;
        _startOff = StartOff.Turn(face[1], s.Ang is { Length: 2 } a ? a[1] : null, size, left);
        start.Ang = new[] { face[0], View.Off(face[1] + _startOff.Value, 0) };
        return start;
    }

    void StartedOff(Dictionary<string, object?> row) =>
        row["start_off"] = !_shown && _startOff is { } o ? Math.Round(o, 1) : null;
}
