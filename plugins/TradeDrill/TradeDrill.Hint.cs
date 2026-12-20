// Where the killer will be (review 1797606066: on spot 8 at "TRADE!" he looked at the Long A doors with
// no enemy in view, 16 timeouts had 0 hits: he didn't know which angle the killer came from; the peeks
// drill's marks, idea 1797596495-1, ported). After a missed_unseen or missed_noshot, or 2 non-trades in a
// row on a spot, its next 2 reps are hinted (Model.cs Progress.Record): through their Wait a red line at
// head height where the killer will stand, a post down to his feet, and a HUD line "killer: Long Doors,
// 1580 u, front-left" (Spot.KillerLine). The cue takes them away. A rep where he saw the killer in under
// 1 s (saw_s) ends the spot's hints. The row logs "hint" and "killer_place" (his pawn's place name). The killer out
// of sight from his spot: a green ring where he sees him, "swing 120 u right to see him" (TradeDrill.Swing.cs).
using System.Drawing;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using DrillCore;
using V3 = System.Numerics.Vector3;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float HeadZ = 64f, HeadHalf = 24f;

    bool _hint;                              // this rep is hinted (row "hint")
    readonly List<CBeam> _hintBeams = new();

    /// <summary>Entering Wait (StartRep): the killer's mark, if the spot's rep is hinted.</summary>
    void Hint(Spot s)
    {
        HideHint();
        LookAt(s);  // TradeDrill.Swing.cs: in sight from here, else where to swing
        _hint = _progress?.Hinted == true;
        if (!_hint || s.Killer.Pos is not { Length: 3 } k) return;
        var head = new V3(k[0], k[1], k[2] + HeadZ);
        var from = s.Me.Pos is { Length: 3 } m ? new V3(m[0], m[1], m[2]) : head;
        var d = new V3(head.X - from.X, head.Y - from.Y, 0);
        var side = d.LengthSquared() > 1f ? V3.Normalize(new V3(-d.Y, d.X, 0)) : V3.UnitX;  // across his view
        foreach (var (a, b, w) in new[] { (head - side * HeadHalf, head + side * HeadHalf, 2f), (head - new V3(0, 0, HeadZ - 2), head, 1.5f) })
            if (Marks.Line(a, b, Color.Red, w) is { } beam) _hintBeams.Add(beam);
        Ring();
        _d.Trace($"hint: the killer at {head.X:0} {head.Y:0} {head.Z:0}, {Hud(s)}");
        _d.Console(Hud(s));  // Big.cs: the HUD says it short
    }

    /// <summary>The mark away (the cue, the rep's end, a restart); the green ring not at the cue.</summary>
    void HideHint(bool cue = false)
    {
        if (!cue) HideRing();
        Marks.Remove(_hintBeams.ToList());
        _hintBeams.Clear();
    }

    /// <summary>The hinted Wait's HUD line.</summary>
    string Hud(Spot s) => s.KillerLine(_progress!.Places[_progress.Current]) + " (red line)" + SwingText(s) + HeightText(s);

    /// <summary>At the cue: the killer's place name once he stands there, before he moves (ReactS).</summary>
    void NotePlace()
    {
        var i = _progress!.Current;
        AddTimer(0.3f, () =>
        {
            if (_progress?.Current == i && Killer()?.PlayerPawn.Value?.LastPlaceName is { Length: > 0 } p)
                _progress.Places[i] = System.Text.RegularExpressions.Regex.Replace(p, "(?<=[a-z])(?=[A-Z])|(?<=[A-Za-z])(?=\\d)", " ");
        }, TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>The result flash's line when this rep brought (or renewed) the spot's hints.</summary>
    string HintText() => _progress!.Hints[_progress.Current] == Progress.HintReps
        ? $"\nNext {Progress.HintReps} reps here: a red line where he will be" : "";
}
