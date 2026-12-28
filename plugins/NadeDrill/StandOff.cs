// NadeDrill: where he stood at the release, said from his view (review 1797770120: the B Entrance
// call missed 251.7 u off with the why "height OK · side OK"; there his feet were within 8 u and the
// box of landed aims was the cause, fixed by 98a3e31, but feet off the spot were only "spot N off",
// no way to go). Spot.Why's "spot N off" (feet over Say u from the lineup's Pos,
// a standing or crouching lineup) now says which way, against his view at the release: "STOOD 38 u
// LEFT / 20 u BACK of the spot ring" (an axis under Part u is left out). With such a part an aim of
// exactly "height OK · side OK" is dropped: his aim was right, his feet were not. A call, whose second
// line is empty otherwise (Drift.cs Note), shows this part on a miss. Every thrown row of a lineup
// with a Pos logs "stand_off" [dx, dy] (world units, his feet less Pos); a miss (not another
// lineup's) of a standing or crouching lineup over Ring u off puts the blue rings of the spot back on
// that lineup's next try, whatever its view, for that try only ("stand_ring" true on its row). The
// pending rings are not kept over a hot reload.
// Self-test (coach.nadestand): the near-miss copy's (coach.nadehelp NEAR) first throw: the bot is
// moved TestLeft u to the left of his view before the release is read.
using System.Drawing;
using CounterStrikeSharp.API.Core;
using Vector3 = System.Numerics.Vector3;
using DrillCore;

namespace NadeDrill;

public static class StandOff
{
    public const float Say = 8f;      // units off Pos: the why names his feet
    public const float Ring = 16f;    // units off Pos on a miss: the next try gets the blue rings back
    const float Part = 4f;            // units along one axis of his view: named
    public const string Ok = "height OK · side OK";   // LandBox.Fix's aim inside the box on both axes
    public const string Word = "STOOD ";
    public const string Test = " (near miss)";   // the self-test's copy (coach.nadehelp NEAR)
    public const float TestLeft = 40f;

    /// <summary>His feet less the lineup's Pos, [dx, dy] in world units.</summary>
    public static float[] Of(float[] at, float[] pos) => new[] { at[0] - pos[0], at[1] - pos[1] };

    /// <summary>"STOOD 38 u LEFT / 20 u BACK of the spot ring": `off` ([dx, dy]) along his view's
    /// `yaw` (forward cos, sin; yaw + is left).</summary>
    public static string Text(float[] off, float yaw)
    {
        var y = yaw * MathF.PI / 180f;
        float fwd = off[0] * MathF.Cos(y) + off[1] * MathF.Sin(y), left = -off[0] * MathF.Sin(y) + off[1] * MathF.Cos(y);
        var parts = new List<string>();
        if (MathF.Abs(left) >= Part) parts.Add($"{MathF.Abs(left):0} u {(left > 0 ? "LEFT" : "RIGHT")}");
        if (MathF.Abs(fwd) >= Part) parts.Add($"{MathF.Abs(fwd):0} u {(fwd > 0 ? "AHEAD" : "BACK")}");
        return Word + string.Join(" / ", parts) + " of the spot ring";
    }

    /// <summary>Feet are judged on these lineups only: a moving one leaves the spot before the release.</summary>
    public static bool Still(Spot s) => s.Move is "standing" or "crouching";
}

public sealed partial class NadeDrill
{
    float[]? _feet;                                  // his feet [x, y] at this throw's release
    readonly HashSet<string> _ringBack = new();      // lineups whose next try shows the blue rings
    readonly HashSet<string> _stoodTest = new();     // self-test: the staged copy moved once

    /// <summary>At the release: his feet (the self-test moves the bot first, see the file).</summary>
    void FeetAt(CCSPlayerPawn pawn)
    {
        if (pawn.AbsOrigin is not { } o) return;
        if (_d.Test && Current is { } s && (s.Label.EndsWith(StandOff.Test) || EdgeStoodTest(s)) && _stoodTest.Add(s.Label))
        {
            var y = pawn.EyeAngles.Y * MathF.PI / 180f;
            pawn.Teleport(new Vector3(o.X - StandOff.TestLeft * MathF.Sin(y), o.Y + StandOff.TestLeft * MathF.Cos(y), o.Z), null, null);
            _d.Trace($"test: moved {StandOff.TestLeft:0} u left of the spot before the release");
        }
        StillTest(pawn);   // LearnStill.cs
        _feet = new[] { o.X, o.Y };
    }

    /// <summary>DrawMarks: the blue rings of the spot when this try has them back (and the view has none).</summary>
    void StandRing(Spot s)
    {
        if (!_ringBack.Contains(s.Label) || _view is "learn" or "hints" || s.Pos is not { Length: 3 } p) return;
        var at = new Vector3(p[0], p[1], p[2]);
        Marks.Ring(at, 8f, Color.DeepSkyBlue, 16, 2f);
        Marks.Ring(at, 16f, Color.DeepSkyBlue, 24, 1.2f);
    }

    /// <summary>The row's "stand_off" and "stand_ring"; a miss far off the spot gives the next try its rings.</summary>
    void Stood(Dictionary<string, object?> row, bool landed, Spot s)
    {
        (row["void_why"], row["still_rule_ok"]) = (_voidWhy, LearnStill.RuleOk());   // LearnStill.cs
        row["stand_ring"] = _ringBack.Remove(s.Label);
        var off = s.Pos is { Length: 3 } p && _feet is { } f ? StandOff.Of(f, p) : null;
        row["stand_off"] = off?.Select(c => Math.Round(c, 1)).ToArray();
        if (!landed && _wrong == null && off != null && StandOff.Still(s) && MathF.Sqrt(off[0] * off[0] + off[1] * off[1]) > StandOff.Ring)
            _ringBack.Add(s.Label);
        _feet = null;
    }

    /// <summary>A call's second line on a miss: only where he stood (Drift.cs Note), "" when his feet were fine (an edge landing: EdgeStood.cs's line).</summary>
    string CallNote(bool landed) => landed ? (_edge is { } e && e.StartsWith(EdgeStood.Right) ? e : "") : _why.Split(", ").FirstOrDefault(p => p.StartsWith(StandOff.Word)) ?? "";
}
