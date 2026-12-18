// What the drill shows him beyond the score: how he released a throw, and after a throw at a
// spot its match target (review 1797520807: the first throw is the test, the second should
// teach, yet the retry landed 870 units off on spot 1 and 575 on spot 5: he guessed). The
// target: a green ring and pillar where his match nade burst (Spot.Land), a red dot at each
// bot's eyes with a red line from the burst (what a flash must see), his own burst in orange
// with a line to the green; a wasted throw's HUD says "340 u short-left" (Miss.cs).
// It stays for the spot's next tries and goes with the spot. F8 (css_util_show) puts him on his
// match spot and angles and draws the target; that throw does not count (as NadeDrill's F8).
using System.Drawing;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;
using Vector3 = System.Numerics.Vector3;

namespace UtilityDrill;

public sealed partial class UtilityDrill
{
    bool _shown, _target;   // this throw on F8's match angles; the target drawn for it

    /// <summary>How he released it: ground speed, in the air, crouched, eye angles, where (null: no pawn).</summary>
    static Release? Released(CCSPlayerPawn? pawn)
    {
        if (pawn is not { IsValid: true, AbsVelocity: { } v }) return null;
        var flags = (PlayerFlags)pawn.Flags;
        var duck = flags.HasFlag(PlayerFlags.FL_DUCKING)
                   || pawn.MovementServices is { } ms && new CCSPlayer_MovementServices(ms.Handle).DuckAmount >= 0.5f;
        return new Release(MathF.Sqrt(v.X * v.X + v.Y * v.Y), !flags.HasFlag(PlayerFlags.FL_ONGROUND), duck,
                           pawn.EyeAngles.X, pawn.EyeAngles.Y, pawn.AbsOrigin is { } o ? new[] { o.X, o.Y, o.Z } : null);
    }

    /// <summary>Why a throw was wasted, for its result flash: "MOVING 143 u/s" (the nade took 1.25 x
    /// of it), else where it burst, "340 u short-left"; null for a useful one or a self-flash.</summary>
    string? Why(Spot s, Miss? miss) =>
        _fx.Useful(s) || _fx.SelfFail(s) ? null : _release is { Moving: true } r ? $"MOVING {r.Speed:0} u/s" : miss?.Line;

    /// <summary>The match target, and his burst `mine` (null: none, or not thrown yet).</summary>
    void DrawTarget(Spot s, float[]? mine)
    {
        ClearMarks();
        _target = true;
        if (s.Land is not { Length: 3 } l) return;
        var land = new Vector3(l[0], l[1], l[2]);
        var eye = s.Pos is { Length: 3 } p ? new Vector3(p[0], p[1], p[2] + Throw.EyeZ) : land;
        Marks.Ring(land, 40f, Color.LimeGreen, 24, 2f);
        Marks.Line(land, land + new Vector3(0, 0, 120f), Color.LimeGreen, 2f);
        foreach (var b in s.Bots.Where(b => b.Length >= 3))
        {
            var at = new Vector3(b[0], b[1], b[2] + Throw.EyeZ);
            Marks.Line(land, at, Color.Red, 1f);
            Marks.Text(at, eye, "\u25CF", Color.Red, 8f);
        }
        if (mine is not { Length: 3 } m) return;
        var his = new Vector3(m[0], m[1], m[2]);
        Marks.Ring(his, 24f, Color.Orange, 16, 1.5f);
        Marks.Line(his, land, Color.Orange, 1.5f);
    }

    /// <summary>After a throw with another try at the spot to come: the target, and a word in chat.</summary>
    void Teach(Spot s)
    {
        DrawTarget(s, _land);
        _d.Me()?.PrintToChat($" {ChatColors.Green}green{ChatColors.Default}: where your match one burst, "
            + $"{ChatColors.Red}red{ChatColors.Default}: their eyes, {ChatColors.Orange}orange{ChatColors.Default}: yours. F8 = your match angles (does not count)");
    }

    /// <summary>F8: on his match spot and angles, the target drawn; this throw does not count.</summary>
    void ShowAngles()
    {
        if (_phase != Phase.Ready || Current is not { } s || _d.Me() is not { } me) return;
        Game.Place(me, new Side { Weapon = s.Weapon, Pos = s.Pos, Ang = s.Ang });
        _shown = true;
        if (!_target) DrawTarget(s, null);
        Repeat();   // its blue ring and dot stay up
        _d.Flash("MATCH ANGLES: does not count", 2f);
        _d.Trace("shown: match angles");
    }
}
