// PeekReplay: where the fight was, idea 1797596495-1 (review 1797596495: spots 5 and 6 each began with 2
// timeout_unseen reps of 12 s, and on spot 10 the bot saw him first in 5 of 6 reps: he didn't know where
// the match fight happened, so he wandered or peeked wide; the head-height line of idea 1797519772-7 brought here).
// After a timeout_unseen or 2 losses in a row on a spot (Model.cs Progress.Record), its next 2 reps show two
// marks for their first HintS: a green ring and post where he stood when the killer shot in the match (his
// path at EngageT), and a red line at head height where the killer stood then (its path at EngageT). Then
// they fade out over FadeS. The row logs "hint"; a hinted win doesn't count toward clearing the spot.
// The HUD names the two colors in four words (idea 1798832836-7: the old 11-word sentence ran across half the
// screen at 62.0 s, while he was already shooting, on a rep of 1.51 s); the full sentence goes to his console.
// The row logs what the HUD said as "hint_said".
using System.Drawing;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using DrillCore;
using V3 = System.Numerics.Vector3;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float HintS = 1.0f, FadeS = 0.4f;
    const int FadeSteps = 4;
    const float HeadZ = 64f, HeadHalf = 20f, RingR = 14f;
    const string HintSays = "Green: you, red: him";  // one sentence (a full stop would be cut there)

    bool _hint;                            // this rep is hinted (row "hint")
    readonly List<(CBeam B, float W)> _hintBeams = new();  // each mark and its full width
    int _hintGen;                          // a fade's timers act only on their own rep's marks
    string? _hintSaid;                     // what the HUD said at this rep's marks (row "hint_said")

    /// <summary>At the rep's start (Place): the marks, if the spot's rep is hinted.</summary>
    void Hint(Spot s)
    {
        HideHint();
        _hint = _progress?.Hint == true && _d.On("hints");
        _hintSaid = null;
        if (!_hint || s.Frames.Count == 0) return;
        var k = Path16.At(s.Frames, s.EngageT);
        var head = new V3(k.X, k.Y, k.Z + HeadZ);
        var me = s.MeFrames.Count > 0 ? Path16.At(s.MeFrames, s.EngageT) : (Pose?)null;
        var from = me is { } m ? new V3(m.X, m.Y, m.Z) : s.Me.Pos is { Length: 3 } p ? new V3(p[0], p[1], p[2]) : head;
        if (me != null)
        {
            for (var i = 0; i < 12; i++)
            {
                float a0 = MathF.Tau * i / 12, a1 = MathF.Tau * (i + 1) / 12;
                Add(from + new V3(RingR * MathF.Cos(a0), RingR * MathF.Sin(a0), 2), from + new V3(RingR * MathF.Cos(a1), RingR * MathF.Sin(a1), 2), Color.Lime, 1.2f);
            }
            Add(from + new V3(0, 0, 2), from + new V3(0, 0, HeadZ), Color.Lime, 1.2f);
        }
        var d = new V3(head.X - from.X, head.Y - from.Y, 0);
        var side = d.LengthSquared() > 1f ? V3.Normalize(new V3(-d.Y, d.X, 0)) : V3.UnitX;  // across his view of it
        Add(head - side * HeadHalf, head + side * HeadHalf, Color.Red, 1.5f);
        _d.Trace($"hint: {_hintBeams.Count} marks, the fight at {head.X:0} {head.Y:0} {head.Z:0}");
        _hintSaid = _d.Flash(HintSays, HintS + FadeS);
        _d.Console("Hint: green where you stood when he shot, red his head then");
        var gen = ++_hintGen;
        for (var i = 1; i <= FadeSteps; i++)
        {
            var left = 1f - (float)i / FadeSteps;
            AddTimer(HintS + FadeS * (i - 1) / (FadeSteps - 1), () => { if (gen == _hintGen) Fade(left); }, TimerFlags.STOP_ON_MAPCHANGE);
        }
    }

    void Add(V3 a, V3 b, Color c, float w)
    {
        if (Marks.Line(a, b, c, w) is { } beam) _hintBeams.Add((beam, w));
    }

    /// <summary>The marks at `left` (1 full, 0 gone): thinner and fainter, gone at 0.</summary>
    void Fade(float left)
    {
        if (left <= 0f)
        {
            HideHint();
            return;
        }
        foreach (var (b, w) in _hintBeams.Where(x => x.B.IsValid))
        {
            var c = b.Render;
            b.Render = Color.FromArgb((int)(255 * left), c.R, c.G, c.B);
            b.Width = b.EndWidth = w * left;
            Utilities.SetStateChanged(b, "CBaseModelEntity", "m_clrRender");
            Utilities.SetStateChanged(b, "CBeam", "m_fWidth");
            Utilities.SetStateChanged(b, "CBeam", "m_fEndWidth");
        }
    }

    /// <summary>The marks away (the rep ended, or the next starts).</summary>
    void HideHint()
    {
        _hintGen++;
        Marks.Remove(_hintBeams.Select(x => x.B).ToList());
        _hintBeams.Clear();
    }

    /// <summary>The flash's line when this rep brought the spot's hints.</summary>
    string HintText() => (_progress?.NewHint == true && _d.On("hints")
        ? $"\nNext {Progress.HintReps} reps here: marks show where the fight was" : "");
}
