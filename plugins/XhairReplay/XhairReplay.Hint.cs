// XhairReplay: the head-height line (idea 1797519772-7, which reps: Hint.cs). A hinted rep, once
// its clock starts (the gun out), draws a faint line where the bot's head is, across his view of
// it, for HintS, then fades it out over FadeS and takes it away; the rep's end takes it away too.
// The row logs "hint". When a rep brings the spot its hinted reps, the pause note says so.
using System.Drawing;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using DrillCore;
using V3 = System.Numerics.Vector3;

namespace XhairReplay;

public sealed partial class XhairReplay
{
    const float HintS = 0.5f, FadeS = 0.3f, LineHalf = 24f, LineW = 0.7f;
    const int FadeSteps = 3;

    bool _hint;                                    // this rep shows the line (row "hint")
    readonly List<CBeam> _hintBeams = new();
    int _hintGen;                                  // a fade's timers act only on their own rep's line

    /// <summary>The clock starts: the line, if the rep is hinted.</summary>
    void Hint(Spot s)
    {
        HideHint();
        if (!_hint || BotSide(s).Pos is not { Length: 3 } k) return;
        var head = new V3(k[0], k[1], k[2] + HeadZ);
        var me = s.Me.Pos is { Length: 3 } m ? new V3(m[0], m[1], m[2]) : head;
        var d = new V3(head.X - me.X, head.Y - me.Y, 0);
        var side = d.LengthSquared() > 1f ? V3.Normalize(new V3(-d.Y, d.X, 0)) : V3.UnitX;
        if (Marks.Line(head - side * LineHalf, head + side * LineHalf, Color.FromArgb(150, 255, 235, 120), LineW) is { } b)
            _hintBeams.Add(b);
        _d.Trace($"hint: the head-height line at {head.X:0} {head.Y:0} {head.Z:0}");
        _d.Flash("The line: his head's height here", HintS + FadeS);
        var gen = ++_hintGen;
        for (var i = 1; i <= FadeSteps; i++)
        {
            var left = 1f - (float)i / FadeSteps;
            AddTimer(HintS + FadeS * (i - 1) / (FadeSteps - 1), () => { if (gen == _hintGen) Fade(left); }, TimerFlags.STOP_ON_MAPCHANGE);
        }
    }

    /// <summary>The line at `left` (1 full, 0 gone): thinner and fainter, gone at 0.</summary>
    void Fade(float left)
    {
        if (left <= 0f)
        {
            HideHint();
            return;
        }
        foreach (var b in _hintBeams.Where(b => b.IsValid))
        {
            var c = b.Render;
            b.Render = Color.FromArgb((int)(150 * left), c.R, c.G, c.B);
            b.Width = b.EndWidth = LineW * left;
            Utilities.SetStateChanged(b, "CBaseModelEntity", "m_clrRender");
            Utilities.SetStateChanged(b, "CBeam", "m_fWidth");
            Utilities.SetStateChanged(b, "CBeam", "m_fEndWidth");
        }
    }

    void HideHint()
    {
        _hintGen++;
        Marks.Remove(_hintBeams.ToList());
        _hintBeams.Clear();
    }

    /// <summary>The pause note's line when this rep brought the spot its hinted reps.</summary>
    string HintNote() => _tally?.Hint.NewOn == true ? $"\nNext {Hints.Reps} reps here: a line shows his head's height" : "";
}
