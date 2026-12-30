// The walk-in bot out from behind cover, and hits through a wall (review 1798650060, Bombsite B vs Catwalk: in the 4
// reps he walked in, 9 of 40 sight traces were clear, two reps unfinished, one timeout, one slow win; the first head
// hits did 28, 47 and 50 damage, a clean AK one there 109 to 110). Before a walk-in spot's first rep of the session,
// where the bot will arrive is traced from both ends of the strafe (StrafeU left and right of the start, less if a
// wall is nearer), eye to his head and chest. One of the four blocked: he goes to the nearest place clear from both,
// on the killer's path (his walk ends there) or up to SideU sideways (the walk's last BlendS bends there). None
// clear: he stays, and a rep he is never seen in ends "blocked", twice in a row parks the spot (StrafeDrill.Unseen.cs).
// Rows: "cover" (null: clear or no walk; "path", "side", "none") and "cover_u" (how far he was moved). The spot's
// "dist" stays: it says long or close pistol.
// A head hit under WallShare of the gun's usual head damage went through something: "through_wall", and the rep adds
// no weight, up or down. Usual: the gun's own damage x head x armor x range falloff (the game's VData). Of 110 first
// head hits in his history 5 are under it (28 to 50 damage), one at 75 %, the rest, up to 2383 u away, at 90 % or more.
// Rows: "through_wall" (null: no head hit), "head_dmg" and "head_usual" (the weakest head hit). HUD unchanged.
// Self-test: head hits are rare there, so the FINISH rep's first hit is judged as a head hit of 40 % ("test_wall").
using System.Numerics;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Core.Attributes.Registration;
using CounterStrikeSharp.API.Modules.Utils;
using V = CounterStrikeSharp.API.Modules.Utils.Vector;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float StrafeU = 40f, SideU = 64f, SideStep = 8f, BlendS = 0.5f, CoverMinDist = 150f, CoverStepZ = 40f;
    const float WallShare = 0.6f, TestWallShare = 0.4f;
    static readonly TraceOptions CoverSolid = new() { InteractsWith = Contents.Solid };
    static readonly TraceOptions CoverBody = new() { InteractsWith = Masks.PlayerSolid };

    readonly Dictionary<Spot, (string? How, double U)> _covers = new();  // the spots looked at (a reload reads new ones)
    (string? How, double U) _cover;
    bool? _wall;
    double? _headDmg, _headUsual;
    bool _testThrough;

    /// <summary>ResetJudge: the spot's bot out from behind cover, once a session.</summary>
    void ResetCover(CCSPlayerController me, Spot s)
    {
        (_wall, _headDmg, _headUsual, _testThrough) = (null, null, null, false);
        if (_covers.TryGetValue(s, out _cover)) return;
        try
        {
            _cover = s.Walk > 0 ? Uncover(me, s) : default;
        }
        catch (Exception e)
        {
            _d.Trace($"cover: untraced ({e.GetType().Name})");
        }
        _covers[s] = _cover;
        if (_cover.How != null) _d.Trace($"cover: {s.Label}, {_cover.How}, the bot moved {_cover.U:0} u to {Xyz(s.Killer.Pos)}");
    }

    static (string?, double) Uncover(CCSPlayerController me, Spot s)
    {
        if (s.Me.Pos is not { Length: 3 } p || s.Me.Ang is not { Length: 2 } a || me.PlayerPawn.Value is not { } pawn) return default;
        var f = s.KillerFrames;
        var (feet, end) = (new Vector3(p[0], p[1], p[2]), At(f[^1]));
        var yaw = a[1] * MathF.PI / 180f;
        var left = new Vector3(-MathF.Sin(yaw), MathF.Cos(yaw), 0) * StrafeU;
        var eyes = new[] { StrafeEnd(feet, left, pawn), StrafeEnd(feet, -left, pawn) };
        if (Open(eyes, end, pawn)) return default;
        var to = Vector3.Normalize((feet - end) with { Z = 0 });
        var side = new Vector3(-to.Y, to.X, 0);
        var tries = Enumerable.Range(0, f.Count - 1).Select(i => (At: At(f[i]), Frame: i)).ToList();
        for (var u = SideStep; u <= SideU; u += SideStep) tries.AddRange(new[] { (end + side * u, -1), (end - side * u, -1) });
        foreach (var (at, frame) in tries.OrderBy(t => Vector3.Distance(t.At, end)))
        {
            if (Vector3.Distance(at, feet) < CoverMinDist || Seat.Floor(at, pawn) is not { } floor
                || MathF.Abs(floor.Z - at.Z) > CoverStepZ || !Open(eyes, floor, pawn)) continue;
            if (frame >= 0) s.KillerFrames = f.Take(frame + 1).ToList();
            else Bend(f, floor - end);
            if (s.KillerFrames.Count < 2) s.KillerFrames = new();  // he stands there at once
            (s.Killer.Pos, s.Killer.Ang) = (new[] { floor.X, floor.Y, floor.Z }, Seat.Facing(floor, feet));
            return (frame >= 0 ? "path" : "side", Math.Round(Vector3.Distance(floor, end)));
        }
        return ("none", 0);
    }

    static Vector3 At(float[] frame) => new(frame[1], frame[2], frame[3]);

    /// <summary>His eye at an end of the strafe, short of a wall.</summary>
    static Vector3 StrafeEnd(Vector3 feet, Vector3 way, CBaseEntity me)
    {
        var from = feet with { Z = feet.Z + 18f };  // over a step
        var r = Trace.TraceHullShape(V3(from), V3(from + way), new V(-16, -16, 0), new V(16, 16, 54), me, CoverBody);
        return feet + way * Math.Clamp(r.Fraction, 0f, 1f) + new Vector3(0, 0, Los.EyeZ);
    }

    /// <summary>From both eyes, his head and chest at `at` (feet) are clear.</summary>
    static bool Open(Vector3[] eyes, Vector3 at, CBaseEntity me) => eyes.All(eye => Hits(eye, at, Los.EyeZ, me) && Hits(eye, at, Los.ChestZ, me));

    static bool Hits(Vector3 eye, Vector3 at, float z, CBaseEntity me) =>
        Trace.TraceEndShape(V3(eye), V3(at with { Z = at.Z + z }), me, CoverSolid).Fraction >= 0.99f;

    static V V3(Vector3 v) => new(v.X, v.Y, v.Z);

    /// <summary>The walk's last BlendS bends to `by` off its end, so he walks there.</summary>
    static void Bend(List<float[]> f, Vector3 by)
    {
        foreach (var x in f)
        {
            var u = Math.Clamp(1f - (f[^1][0] - x[0]) / BlendS, 0f, 1f);
            (x[1], x[2], x[3]) = (x[1] + by.X * u, x[2] + by.Y * u, x[3] + by.Z * u);
        }
    }

    /// <summary>His hit on the bot's head: through a wall when it did under WallShare of the usual.</summary>
    [GameEventHandler]
    public HookResult OnHeadHit(EventPlayerHurt e, GameEventInfo info)
    {
        if (_phase is not (Phase.Live or Phase.Fight) || !_d.IsMe(e.Attacker) || !_d.IsBot(e.Userid)) return HookResult.Continue;
        var test = TestFollowHere() && !_tapRep && _firstHitAt == null;
        if ((!test && e.Hitgroup != HitgroupHead) || e.Attacker is not { } me || e.Userid is not { } bot) return HookResult.Continue;
        if (me.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value?.GetVData<CCSWeaponBaseVData>() is not { Damage: > 0 } gun
            || e.Weapon.Contains("knife") || Los.Feet(me) is not { } a || Los.Feet(bot) is not { } b) return HookResult.Continue;
        var armor = test || e.DmgArmor > 0 ? Math.Min(1f, gun.ArmorRatio / 2f) : 1f;  // the helmet took its part
        var usual = gun.Damage * gun.HeadshotMultiplier * armor * MathF.Pow(gun.RangeModifier, Vector3.Distance(a, b) / 500f);
        var dmg = test ? usual * TestWallShare : e.DmgHealth;
        _testThrough |= test;
        if (_headDmg is { } d0 && _headUsual is { } u0 && d0 / u0 <= dmg / usual) return HookResult.Continue;  // the weakest one tells
        (_headDmg, _headUsual, _wall) = (Math.Round(dmg, 1), Math.Round(usual, 1), usual * WallShare > dmg);
        if (_wall == true) _d.Trace($"through a wall: a head hit of {dmg:0}, usually {usual:0}");
        return HookResult.Continue;
    }

    Dictionary<string, object?> CoverRow() => new()
    {
        ["cover"] = _cover.How, ["cover_u"] = _cover.How is "path" or "side" ? _cover.U : null, ["through_wall"] = _wall,
        ["head_dmg"] = _headDmg, ["head_usual"] = _headUsual, ["test_wall"] = _testThrough ? true : null,
    };
}
